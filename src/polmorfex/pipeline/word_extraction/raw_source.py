"""The raw source of one source, as Stages 00b and 00c read it."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.word_extraction.raw_records import (
    native_columns,
    read_raw_records,
)
from polmorfex.readers import READERS_BY_ID

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.pipeline.word_extraction.dataclasses import Record


@dataclass(frozen=True, slots=True)
class RawSource:
    """The raw export of one source, read from its files."""

    root: Path
    source: str
    files: dict[str, dict[str, dict[str, Any]]]

    def columns(self, table: str) -> tuple[str, ...]:
        """Return the column names of ``table`` across all files."""
        return tuple(
            dict.fromkeys(
                name
                for tables in self.files.values()
                if table in tables
                for name in native_columns(tables[table])
                if name != "dataset"
            )
        )

    def ordered_files(self) -> list[str]:
        """Return the files of the source in its declared order."""
        order = READERS_BY_ID[self.source].files
        return sorted(
            self.files,
            key=lambda file: (
                order.index(file) if file in order else len(order)
            ),
        )

    def records(self, table: str) -> Iterator[Record]:
        """Yield the records of ``table``, files in the source order."""
        for file in self.ordered_files():
            tables = self.files[file]
            if table not in tables:
                continue
            path = self.root / tables[table]["path"]
            yield from read_raw_records(path, file, table, tables[table])
