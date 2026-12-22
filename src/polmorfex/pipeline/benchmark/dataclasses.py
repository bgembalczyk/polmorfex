"""Dataclasses for the reproducible stage benchmark runner."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_STAGES_DIR,
)

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class BenchmarkOptions:
    """Configuration for a reproducible pipeline benchmark run."""

    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    stages_dir: Path = DEFAULT_STAGES_DIR
    start: str = "00a"
    end: str = "04"
    workers: int | None = None
    source_ids: frozenset[str] | None = None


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
