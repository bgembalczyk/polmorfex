"""Dataclasses of the ``merged_sources`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import (
    DEFAULT_MERGED_SOURCES_DIR,
    DEFAULT_PARSED_SOURCES_DIR,
)
from polmorfex.pipeline.stage_options import StageOptions

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class MergedSourcesOptions(StageOptions):
    """Paths and source selection for Stage 00d."""

    parsed_sources_dir: Path = DEFAULT_PARSED_SOURCES_DIR
    output_dir: Path = DEFAULT_MERGED_SOURCES_DIR
    source_ids: frozenset[str] | None = None
