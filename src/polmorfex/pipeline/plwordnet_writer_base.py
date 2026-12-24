"""Shared base state for normalized plWordNet table writers."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, ClassVar

from polmorfex.core.io import SampledTsvWriter, escape

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

PLWN_SOURCE = "plwordnet"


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
    rel_types: dict[str, str]
    public: bool = True
    rel_writer: SampledTsvWriter | None = None
    ex_writer: SampledTsvWriter | None = None
    _seen_types: set[str] = field(default_factory=set)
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

    def _stream_relations(
        self,
        stack: ExitStack,
        row_num: int,
        relations: list[tuple[str, str, str]],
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
        for rel_type, target, dc_type in relations:
            if dc_type:
                self._seen_types.add(dc_type)
            vals = (
                str(row_num),
                escape(rel_type),
                escape(target),
                escape(dc_type),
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
