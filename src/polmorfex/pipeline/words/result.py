"""The ``WordsResult`` dataclass."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class WordsResult:
    """Summary of a completed word collection."""

    data_path: Path
    sample_path: Path
    summary_path: Path
    total_words: int
    total_removed: int
    sample_rows: int
    elapsed_seconds: float
    workers: int
