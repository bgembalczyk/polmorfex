"""Dataclasses of the ``raw_sources`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_RAW_SOURCES_DIR,
)
from polmorfex.pipeline.source_table_result import SourceTableResult
from polmorfex.pipeline.stage_options import StageOptions

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class RawSourcesOptions(StageOptions):
    """Paths and concurrency for Stage 00a."""

    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = DEFAULT_RAW_SOURCES_DIR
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
