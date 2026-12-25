"""The raw source of one source, as Stages 00b and 00c read it."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.word_extraction.raw_records import (
    native_columns,
    read_scattered_rows,
)
from polmorfex.pipeline.word_extraction.record import Record
from polmorfex.pipeline.word_extraction.registry import FILE_ORDER

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from pathlib import Path

    from polmorfex.pipeline.lifted_tables.row import Row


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
        order = FILE_ORDER.get(self.source, ())
        return sorted(
            self.files,
            key=lambda file: (
                order.index(file) if file in order else len(order)
            ),
        )

    def mergeable(self) -> bool:
        """Tell whether all files of the source have the same tables.

        Files with the same tables, columns and JSON columns are
        written to one table, one file after the other.
        """
        files = list(self.files.values())
        first = files[0]
        return len(files) > 1 and all(
            tables.keys() == first.keys()
            and all(
                tables[name]["columns"] == first[name]["columns"]
                and tables[name]["json_columns"] == first[name]["json_columns"]
                for name in tables
            )
            for tables in files[1:]
        )

    def records(self, table: str) -> Iterator[Record]:
        """Yield the records of ``table``, files in the source order."""
        yield from self.records_in(table, self.ordered_files())

    def scattered_rows(
        self, table: str, files: Sequence[str], key_column: str
    ) -> dict[str, list[Row]]:
        """Return the rows of keys whose rows do not stand together."""
        tables = [
            (self.root / raw_table["path"], file, raw_table)
            for file in files
            if (raw_table := self.files[file].get(table)) is not None
        ]
        return read_scattered_rows(tables, key_column)

    def records_in(self, table: str, files: Sequence[str]) -> Iterator[Record]:
        """Yield the records of ``table`` in ``files``, in their order.

        The records come from the ``Record`` factory, one file after
        the other; files without ``table`` are skipped.
        """
        for file in files:
            raw_table = self.files[file].get(table)
            if raw_table is None:
                continue
            path = self.root / raw_table["path"]
            yield from Record.read(path, file, table, raw_table)
