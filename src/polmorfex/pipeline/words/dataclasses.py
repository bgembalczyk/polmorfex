"""Dataclasses of the ``words`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_PARSED_SOURCES_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORDS_DIR,
)
from polmorfex.pipeline.stage_result import StageResult

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class WordsOptions:
    """Paths and parameters for the word list."""

    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = DEFAULT_WORDS_DIR
    sample_modulus: int = SAMPLE_MODULUS
    workers: int | None = None
    parsed_sources_dir: Path = DEFAULT_PARSED_SOURCES_DIR


@dataclass(frozen=True, slots=True)
class WordsResult(StageResult):
    """Summary of a completed word collection."""

    data_path: Path
    sample_path: Path
    total_words: int
    total_removed: int
    sample_rows: int
    workers: int
