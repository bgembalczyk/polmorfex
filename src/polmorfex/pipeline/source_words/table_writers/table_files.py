"""File layout and row-writing helpers of one Stage 00b table."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.constants import TSV_SUFFIX
from polmorfex.pipeline.kaikki_deferral import DROPPED_COLUMNS
from polmorfex.pipeline.singleton_lists import DEFERRED_DIRNAME
from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter

if TYPE_CHECKING:
    from collections.abc import Sequence
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )


@dataclass(slots=True)
class TableFiles:
    """Table root, source name, public flag and row writing."""

    root: Path
    source: str
    public: bool
    layout: ColumnLayout

    def public_row(
        self, writer: TableTsvWriter, values: tuple[str, ...]
    ) -> list[str] | None:
        """Return the sample row matching ``writer.sample_columns``."""
        if not self.public:
            return None
        if len(writer.sample_columns) > len(values) - len(writer.left_out):
            return [*values, self.source]
        return list(values)

    def dropped(self, target: Path) -> dict[str, str]:
        """Return the columns left out of the table at ``target``."""
        if (
            self.layout.listed is None
            or DEFERRED_DIRNAME in target.relative_to(self.root).parts
        ):
            return {}
        return DROPPED_COLUMNS.get(self.source, {}).get(target.stem, {})

    def write_row(
        self,
        writer: TableTsvWriter,
        values: tuple[str, ...],
        sampling: tuple[bool, str],
    ) -> None:
        """Write ``values`` to ``writer`` and to its public sample."""
        sampled, key = sampling
        writer.write_public(
            values,
            self.public_row(writer, values),
            sampled=sampled,
            key=key,
        )

    def related_file(
        self,
        writer: TableTsvWriter,
        columns: tuple[str, ...],
        json_columns: tuple[str, ...],
    ) -> dict[str, Any]:
        """Describe one sidecar table of ``related``."""
        entry = writer.summary(self.root)
        entry["columns"] = list(columns)
        entry["json_columns"] = list(json_columns)
        return entry

    def sidecar_writer(
        self,
        stack: ExitStack,
        writers: dict[str, TableTsvWriter],
        location: tuple[str, Path],
        table: tuple[str, Sequence[str]],
    ) -> TableTsvWriter:
        """Return the sidecar writer of ``part``, opening it once."""
        part, active_target = location
        name, columns = table
        if part not in writers:
            fname = self.layout.sidecar_name(part, f"{name}{TSV_SUFFIX}")
            target = active_target.with_name(fname)
            writers[part] = TableTsvWriter.open(
                stack, target, list(columns), self.dropped(target)
            )
        return writers[part]
