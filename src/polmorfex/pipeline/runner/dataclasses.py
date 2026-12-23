"""Data classes describing a full pipeline run."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_STAGES_DIR,
)
from polmorfex.pipeline.runner.constants import STAGES

_RANGE_START_ALIASES: dict[str, str] = {"00": "00a", "03": "03a"}
_RANGE_END_ALIASES: dict[str, str] = {"00": "00c", "03": "03d"}

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class StageDefinition:
    """Static declaration of a pipeline stage in the DAG."""

    name: str
    dirname: str
    depends_on: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PipelineOptions:
    """Top-level paths and concurrency for a full pipeline run."""

    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    stages_dir: Path = DEFAULT_STAGES_DIR
    workers: int | None = None
    from_stage: str = "00"
    to_stage: str = "04"
    source_ids: frozenset[str] | None = None

    def stage_range(self) -> range:
        """Return the inclusive indexes of the selected stages."""
        start = _RANGE_START_ALIASES.get(self.from_stage, self.from_stage)
        end = _RANGE_END_ALIASES.get(self.to_stage, self.to_stage)
        if start not in STAGES or end not in STAGES:
            msg = f"Unknown stage range: {start}..{end}"
            raise ValueError(msg)
        first, last = STAGES.index(start), STAGES.index(end)
        if first > last:
            msg = f"Reversed stage range: {start}..{end}"
            raise ValueError(msg)
        return range(first, last + 1)
