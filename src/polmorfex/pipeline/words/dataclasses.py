"""Dataclasses of the ``words`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORDS_DIR,
)
from polmorfex.pipeline.words.constants import DEFAULT_WORD_LIST_MODULUS

if TYPE_CHECKING:
    from collections import Counter
    from pathlib import Path

    from polmorfex.pipeline.types import Removed


@dataclass(frozen=True, slots=True)
class WordsOptions:
    """Paths and parameters for the word list."""

    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = DEFAULT_WORDS_DIR
    sample_modulus: int = DEFAULT_WORD_LIST_MODULUS
    workers: int | None = None
    parsed_sources_dir: Path | None = None
    aggregation_engine: Literal["python", "duckdb"] = "python"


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


@dataclass(frozen=True, slots=True)
class MergedWords:
    """The merged word table, with what was counted and removed."""

    table: dict[str, object]
    sample_rows: int
    stats: Counter[str]
    removed: Removed
