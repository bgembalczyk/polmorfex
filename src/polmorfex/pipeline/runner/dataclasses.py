"""Data classes describing a full pipeline run."""

from dataclasses import dataclass

from polmorfex.pipeline.run_options import RunOptions
from polmorfex.pipeline.runner.constants import STAGES

_RANGE_START_ALIASES: dict[str, str] = {"00": "00a", "03": "03a"}
_RANGE_END_ALIASES: dict[str, str] = {"00": "00c", "03": "03c"}


@dataclass(frozen=True, slots=True)
class StageDefinition:
    """Static declaration of a pipeline stage in the DAG."""

    name: str
    dirname: str
    depends_on: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class PipelineOptions(RunOptions):
    """Top-level paths and concurrency for a full pipeline run."""

    from_stage: str = "00"
    to_stage: str = "03c"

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
