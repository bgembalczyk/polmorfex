"""Reproducible stage benchmark runner for AUD-07 and AUD-23.

Re-exports the public API of the
:mod:`polmorfex.pipeline.benchmark` package.
"""

from polmorfex.pipeline.benchmark.dataclasses import (
    BenchmarkOptions,
    BenchmarkReport,
    StageMeasurement,
)
from polmorfex.pipeline.benchmark.functions import (
    current_git_rev,
    directory_stats,
    main,
    peak_rss_mb,
    process_cpu_seconds,
    run_benchmark,
    write_benchmark_report,
)

__all__ = [
    "BenchmarkOptions",
    "BenchmarkReport",
    "StageMeasurement",
    "current_git_rev",
    "directory_stats",
    "main",
    "peak_rss_mb",
    "process_cpu_seconds",
    "run_benchmark",
    "write_benchmark_report",
]
