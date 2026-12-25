"""Shared base state for normalized plWordNet table writers."""

from collections import Counter, defaultdict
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
        PlwnNodes,
        PlwnRelation,
        PlwnState,
    )

PLWN_SOURCE = "plwordnet"
EXPORT_COMPATIBILITY_REASON = "export_compatibility"
MALFORMED_DEFINITION_REASON = "malformed_definition"
SYNONYM_DEFINITION_REASON = "synonym_as_definition"
PLACEHOLDER_EXAMPLE_REASON = "placeholder_example"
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
# The columns of each table of deferred elements.
_DEFERRED_TABLES = {
    "sense_relations": _DEFERRED_RELATION_COLUMNS,
    "synset_relations": _DEFERRED_RELATION_COLUMNS,
    "synset_definitions": ("synset_id", "definition", DEFER_REASON_COLUMN),
    "sense_examples": ("sense_id", "text", DEFER_REASON_COLUMN),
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
    )


def file_meta(
    root: Path, writer: SampledTsvWriter, columns: tuple[str, ...]
) -> dict[str, Any]:
    """Build SUMMARY metadata for one companion table file."""
    meta: dict[str, Any] = writer.summary(root)
    meta["columns"] = list(columns)
    meta["json_columns"] = []
    return meta


@dataclass(slots=True)
class PlWordNetWriterBase:
    """Common fields for plWordNet companion-table writers."""

    root: Path
    directory: Path
    state: PlwnState
    public: bool = True
    ex_writer: SampledTsvWriter | None = None
    _deferred: dict[str, SampledTsvWriter] = field(default_factory=dict)
    _reasons: defaultdict[str, Counter[str]] = field(
        default_factory=lambda: defaultdict(Counter)
    )
    rel_table: ClassVar[str]
    ex_table: ClassVar[str]
    ex_columns: ClassVar[tuple[str, ...]]

    def _defer(
        self,
        stack: ExitStack,
        table: str,
        values: tuple[str, ...],
        *,
        sampled: bool,
        key: str,
    ) -> None:
        """Write one element, whose last value is the reason."""
        writer = self._deferred.get(table)
        if writer is None:
            writer = open_sampled_tsv(
                stack,
                self.root
                / DEFERRED_DIRNAME
                / self.directory.relative_to(self.root)
                / f"{table}{TSV_SUFFIX}",
                _DEFERRED_TABLES[table],
            )
            self._deferred[table] = writer
        self._reasons[table][values[-1]] += 1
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
            meta = file_meta(self.root, writer, _DEFERRED_TABLES[table])
            meta["reasons"] = dict(self._reasons[table])
            entries[f"deferred_{table}_file"] = meta
        return entries

    def _add_node(
        self,
        stack: ExitStack,
        nodes: PlwnNodes,
        node_id: str,
        relations: list[PlwnRelation],
        *,
        sampling: tuple[bool, str],
    ) -> int:
        """Add a node with its active relations; return its row."""
        row_num = nodes.add(node_id, sampling)
        sampled, key = sampling
        for relation in self._defer_noted(
            stack, node_id, relations, sampled=sampled, key=key
        ):
            relation_key = relation.record_type(self.state.types)
            nodes.relations.append((row_num, relation_key, relation.target))
        return row_num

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

    def _examples_entry(self, affected_rows: int) -> dict[str, Any]:
        """Build the SUMMARY entry for the examples table."""
        if self.ex_writer is None:
            return {}
        meta = file_meta(self.root, self.ex_writer, self.ex_columns)
        return {"examples_file": {**meta, "affected_rows": affected_rows}}
