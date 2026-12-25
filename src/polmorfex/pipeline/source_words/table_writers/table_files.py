"""File layout and row-writing helpers of one Stage 00b table."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.source_words.table_tsv_writer import (
        TableTsvWriter,
    )


@dataclass(slots=True)
class TableFiles:
    """Table root, source name, public flag and row writing."""

    root: Path
    source: str
    public: bool

    def public_row(
        self, writer: TableTsvWriter, values: tuple[str, ...]
    ) -> list[str] | None:
        """Return the sample row matching ``writer.sample_columns``."""
        if not self.public:
            return None
        if len(writer.sample_columns) > len(values):
            return [*values, self.source]
        return list(values)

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
