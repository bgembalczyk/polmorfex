"""JSONL record reading for Stage 00b."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.word_extraction.raw_records import parse_jsonl_rows

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.pipeline.lifted_tables.row import Row


@dataclass(frozen=True, slots=True)
class Record:
    """One row of a raw Stage 00a table."""

    file: str
    table: str
    number: int
    cells: Row

    @classmethod
    def read_jsonl(
        cls,
        path: Path,
        file: str,
        table: str,
        summary: dict[str, Any],
    ) -> Iterator[Record]:
        """Read Stage 00a JSONL rows as ``Record``s."""
        with path.open(encoding="utf-8") as handle:
            rows = parse_jsonl_rows(handle, file, summary)
            for number, cells in enumerate(rows, start=1):
                yield Record(file, table, number, cells)
