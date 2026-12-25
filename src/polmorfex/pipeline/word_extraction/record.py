"""Record of the ``word_extraction`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from pathlib import Path

    from polmorfex.pipeline.lifted_tables.row import Row


@dataclass(frozen=True, slots=True)
class Record:
    """One row of a raw source table."""

    file: str
    table: str
    number: int
    cells: Row

    def values_for(self, columns: Sequence[str]) -> tuple[str, ...]:
        """Return the cells of this record for ``columns``."""
        return tuple(self.cells.get(name, "") for name in columns)

    @classmethod
    def read(
        cls,
        path: Path,
        file: str,
        table: str,
        summary: dict[str, Any],
    ) -> Iterator[Record]:
        """Read the rows of a Stage 00a or 00b table as records."""
        # Local import: raw_records.py imports Record from this
        # module at module level (line 81), so a top-level import
        # would be circular.
        from polmorfex.pipeline.word_extraction.raw_records import (  # noqa: PLC0415
            read_raw_records,
        )

        return read_raw_records(path, file, table, summary)
