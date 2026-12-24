"""Shared result of stages exporting per-source tables."""

from dataclasses import dataclass

from polmorfex.pipeline.stage_result import StageResult


@dataclass(frozen=True, slots=True)
class SourceTableResult(StageResult):
    """Counts of the exported per-source tables."""

    sources: int
    records: int
