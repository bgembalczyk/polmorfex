"""Dataclasses of the ``source_words`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import (
    DEFAULT_RAW_SOURCES_DIR,
    DEFAULT_SOURCE_WORDS_DIR,
    DEFAULT_SOURCES_DIR,
)
from polmorfex.readers import READERS_BY_ID

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path
    from typing import Any


@dataclass(frozen=True, slots=True)
class SourceWordsOptions:
    """Paths and optional source IDs for Stage 00b."""

    raw_dir: Path = DEFAULT_RAW_SOURCES_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    output_dir: Path = DEFAULT_SOURCE_WORDS_DIR
    sources: tuple[str, ...] = ()
    workers: int | None = None


@dataclass(frozen=True, slots=True)
class SourceWordsResult:
    """Summary of the exported word tables."""

    summary_path: Path
    sources: int
    records: int
    elapsed_seconds: float


@dataclass(frozen=True, slots=True)
class Record:
    """One row of a raw source table."""

    file: str
    table: str
    number: int
    cells: dict[str, str]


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
                for name in tables[table]["columns"]
                if name != "dataset"
            )
        )

    def records(self, table: str) -> Iterator[Record]:
        """Yield the records of ``table``, files in the source order."""
        from polmorfex.pipeline.source_words.functions import (  # noqa: PLC0415
            read_raw_records,
        )

        order = READERS_BY_ID[self.source].files
        files = sorted(
            self.files,
            key=lambda file: (
                order.index(file) if file in order else len(order)
            ),
        )
        for file in files:
            tables = self.files[file]
            if table not in tables:
                continue
            path = self.root / tables[table]["path"]
            yield from read_raw_records(path, file, table, tables[table])
