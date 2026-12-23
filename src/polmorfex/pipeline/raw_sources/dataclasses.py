"""Dataclasses of the ``raw_sources`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_RAW_SOURCES_DIR,
    DEFAULT_SOURCES_DIR,
)
from polmorfex.pipeline.source_table_result import SourceTableResult

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class RawSourcesOptions:
    """Paths and concurrency for Stage 00a."""

    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = DEFAULT_RAW_SOURCES_DIR
    workers: int | None = None
    source_ids: frozenset[str] | None = None


@dataclass(frozen=True, slots=True)
class RawSourcesResult(SourceTableResult):
    """Summary of the source-native exports."""


@dataclass(frozen=True, slots=True)
class Input:
    """A declared input file of a source."""

    source: str
    declared_path: str
    path: Path
    declared_sha256: str | None
    split: str = ""
