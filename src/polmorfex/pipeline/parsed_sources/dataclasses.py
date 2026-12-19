"""Dataclasses of the ``parsed_sources`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import (
    DEFAULT_PARSED_SOURCES_DIR,
    DEFAULT_SOURCE_WORDS_DIR,
    DEFAULT_SOURCES_DIR,
)

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class ParsedSourcesOptions:
    """Paths and concurrency for Stage 00c."""

    sources_dir: Path = DEFAULT_SOURCES_DIR
    source_words_dir: Path = DEFAULT_SOURCE_WORDS_DIR
    output_dir: Path = DEFAULT_PARSED_SOURCES_DIR
    workers: int | None = None
    source_ids: frozenset[str] | None = None


@dataclass(frozen=True, slots=True)
class ParsedSourcesResult:
    """Summary of the parsed source exports."""

    summary_path: Path
    sources: int
    records: int
    elapsed_seconds: float
