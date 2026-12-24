"""Dataclasses for the reproducible stage benchmark runner."""

from dataclasses import dataclass

from polmorfex.pipeline.run_options import RunOptions


@dataclass(frozen=True, slots=True, kw_only=True)
class BenchmarkOptions(RunOptions):
    """Configuration for a reproducible pipeline benchmark run."""

    start: str = "00a"
    end: str = "03c"


@dataclass(frozen=True, slots=True)
class StageMeasurement:
    """Measured runtime, memory, and artifact size for one stage."""

    stage: str
    dirname: str
    wall_seconds: float
    cpu_seconds: float
    peak_rss_mb: float
    output_bytes: int
    file_count: int


@dataclass(frozen=True, slots=True)
class BenchmarkReport:
    """Complete benchmark report with provenance and stage metrics."""

    timestamp_utc: str
    python_version: str
    platform: str
    git_rev: str
    start: str
    end: str
    workers: int | None
    sources: list[str] | None
    total_wall_seconds: float
    stages: list[StageMeasurement]
