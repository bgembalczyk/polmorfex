"""Data classes describing a full pipeline run."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import DEFAULT_DOWNLOADS_DIR, DEFAULT_STAGES_DIR
from polmorfex.pipeline.runner.constants import STAGES
from polmorfex.pipeline.runner.stage_tasks import BUILDERS, StagePaths
from polmorfex.pipeline.stage_options import StageOptions

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.runner.protocols import StageTask

_RANGE_START_ALIASES: dict[str, str] = {"00": "00a"}
_RANGE_END_ALIASES: dict[str, str] = {"00": "00c"}


@dataclass(frozen=True, slots=True)
class StageDefinition:
    """Static declaration of a pipeline stage in the DAG."""

    name: str
    dirname: str
    depends_on: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class PipelineOptions(StageOptions):
    """Top-level paths and concurrency for a full pipeline run."""

    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    stages_dir: Path = DEFAULT_STAGES_DIR
    source_ids: frozenset[str] | None = None
    from_stage: str = "00"
    to_stage: str = "00c"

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

    def stage_tasks(self) -> tuple[StageTask, ...]:
        """Bind every stage task to this run's options and paths."""
        paths = StagePaths.of(self.stages_dir)
        return tuple(BUILDERS[stage](paths, self) for stage in STAGES)
