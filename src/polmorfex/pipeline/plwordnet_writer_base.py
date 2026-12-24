"""Shared base state for normalized plWordNet table writers."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, ClassVar

from polmorfex.core.io import SampledTsvWriter, escape
from polmorfex.pipeline.constants import TSV_SUFFIX
from polmorfex.pipeline.singleton_lists.constants import (
    DEFER_REASON_COLUMN,
    DEFERRED_DIRNAME,
)

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.plwordnet_relations import (
        PlwnRelation,
        RelationType,
    )

PLWN_SOURCE = "plwordnet"
EXPORT_COMPATIBILITY_REASON = "export_compatibility"
MALFORMED_DEFINITION_REASON = "malformed_definition"
_DEFERRED_RELATION_COLUMNS = (
    "source_id",
    "target_id",
    "rel_type",
    "note",
    "dc_description",
    "dc_identifier",
    "dc_relation",
    "dc_type",
    DEFER_REASON_COLUMN,
)
# The columns and the only reason of each table of deferred elements.
_DEFERRED_TABLES = {
    "sense_relations": (
        _DEFERRED_RELATION_COLUMNS,
        EXPORT_COMPATIBILITY_REASON,
    ),
    "synset_relations": (
        _DEFERRED_RELATION_COLUMNS,
        EXPORT_COMPATIBILITY_REASON,
    ),
    "synset_definitions": (
        ("synset_id", "definition", DEFER_REASON_COLUMN),
        MALFORMED_DEFINITION_REASON,
    ),
}


def strip_prefix(value: str, prefix: str, label: str) -> str:
    """Strip expected ``prefix`` from ``value`` or raise."""
    if not value.startswith(prefix):
        msg = f"Expected {label} with prefix {prefix!r}, got {value!r}"
        raise ValueError(msg)
    return value.removeprefix(prefix)


def open_sampled_tsv(
    stack: ExitStack, target: Path, columns: tuple[str, ...]
) -> SampledTsvWriter:
    """Open a ``SampledTsvWriter`` for a plWordNet companion TSV."""
    return SampledTsvWriter(
        stack,
        (target, target.with_name(f"sample_{target.name}")),
        list(columns),
        public_sources=0,
    )


@dataclass(slots=True)
class PlWordNetWriterBase:
    """Common fields for plWordNet companion-table writers."""

    root: Path
    directory: Path
    rel_types: dict[str, RelationType]
    public: bool = True
    rel_writer: SampledTsvWriter | None = None
    ex_writer: SampledTsvWriter | None = None
    _seen_types: set[str] = field(default_factory=set)
    _deferred: dict[str, SampledTsvWriter] = field(default_factory=dict)
    id_prefix: ClassVar[str]
    rel_table: ClassVar[str]
    rel_columns: ClassVar[tuple[str, ...]]
    ex_table: ClassVar[str]
    ex_columns: ClassVar[tuple[str, ...]]

    def _file_meta(
        self,
        writer: SampledTsvWriter,
        columns: tuple[str, ...],
        affected_rows: int,
    ) -> dict[str, Any]:
        """Build SUMMARY metadata for one companion table file."""
        meta: dict[str, Any] = writer.summary(self.root)
        meta["columns"] = list(columns)
        meta["json_columns"] = []
        meta["affected_rows"] = affected_rows
        return meta

    def _defer(
        self,
        stack: ExitStack,
        table: str,
        values: tuple[str, ...],
        *,
        sampled: bool,
        key: str,
    ) -> None:
        """Write one element to a table below ``deferred/``."""
        writer = self._deferred.get(table)
        if writer is None:
            writer = open_sampled_tsv(
                stack,
                self.root
                / DEFERRED_DIRNAME
                / self.directory.relative_to(self.root)
                / f"{table}{TSV_SUFFIX}",
                _DEFERRED_TABLES[table][0],
            )
            self._deferred[table] = writer
        writer.write_public(
            values,
            [*values, PLWN_SOURCE] if self.public else None,
            sampled=sampled,
            key=key,
        )

    def _defer_noted(
        self,
        stack: ExitStack,
        source_id: str,
        relations: list[PlwnRelation],
        *,
        sampled: bool,
        key: str,
    ) -> list[PlwnRelation]:
        """Defer the relations with a note and return the others."""
        kept: list[PlwnRelation] = []
        for relation in relations:
            if not relation.is_deferred(source_id):
                kept.append(relation)
                continue
            cells = (source_id, *relation, EXPORT_COMPATIBILITY_REASON)
            self._defer(
                stack,
                self.rel_table.removesuffix(TSV_SUFFIX),
                tuple(escape(cell) for cell in cells),
                sampled=sampled,
                key=key,
            )
        return kept

    def deferred_summary(self) -> dict[str, Any]:
        """Build SUMMARY entries for the deferred elements."""
        entries: dict[str, Any] = {}
        for table, writer in self._deferred.items():
            columns, reason = _DEFERRED_TABLES[table]
            meta = writer.summary(self.root)
            meta["columns"] = list(columns)
            meta["json_columns"] = []
            meta["reasons"] = {reason: writer.rows}
            entries[f"deferred_{table}_file"] = meta
        return entries

    def _stream_relations(
        self,
        stack: ExitStack,
        row_num: int,
        relations: list[PlwnRelation],
        *,
        sampled: bool,
        key: str,
    ) -> None:
        """Open the relations file on demand and stream its rows."""
        rel_writer = self.rel_writer
        if rel_writer is None:
            rel_writer = open_sampled_tsv(
                stack, self.directory / self.rel_table, self.rel_columns
            )
            self.rel_writer = rel_writer
        for relation in relations:
            number = relation.record_type(self.rel_types)
            if number:
                self._seen_types.add(number)
            target = strip_prefix(
                relation.target, self.id_prefix, "relation target"
            )
            vals = (
                str(row_num),
                escape(relation.rel_type),
                escape(target),
                escape(number),
            )
            rel_writer.write_public(
                vals,
                [*vals, PLWN_SOURCE] if self.public else None,
                sampled=sampled,
                key=key,
            )

    def _stream_examples(
        self,
        stack: ExitStack,
        row_num: int,
        texts: list[str],
        *,
        sampled: bool,
        key: str,
    ) -> None:
        """Open the examples file on demand and stream its rows."""
        ex_writer = self.ex_writer
        if ex_writer is None:
            ex_writer = open_sampled_tsv(
                stack, self.directory / self.ex_table, self.ex_columns
            )
            self.ex_writer = ex_writer
        for text in texts:
            vals = (str(row_num), escape(text))
            ex_writer.write_public(
                vals,
                [*vals, PLWN_SOURCE] if self.public else None,
                sampled=sampled,
                key=key,
            )

    def _companion_entries(
        self, rel_count: int, ex_count: int
    ) -> dict[str, Any]:
        """Build relations/examples SUMMARY entries for the tables."""
        entries: dict[str, Any] = {}
        if self.rel_writer is not None:
            entries["relations_file"] = self._file_meta(
                self.rel_writer, self.rel_columns, rel_count
            )
        if self.ex_writer is not None:
            entries["examples_file"] = self._file_meta(
                self.ex_writer, self.ex_columns, ex_count
            )
        return entries
