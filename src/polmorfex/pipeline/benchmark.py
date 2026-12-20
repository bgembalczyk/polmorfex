"""Reproducible stage benchmark runner for AUD-07 and AUD-23."""

import argparse
import json
import platform
import resource
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_STAGES_DIR,
)
from polmorfex.pipeline.runner import (
    STAGE_BY_NAME,
    STAGES,
    PipelineOptions,
    run_pipeline,
)

if TYPE_CHECKING:
    from collections.abc import Sequence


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


def current_git_rev() -> str:
    """Return the short Git HEAD revision, or ``unknown``."""
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],  # noqa: S607
            stderr=subprocess.DEVNULL,
            text=True,
        )
    except OSError, subprocess.CalledProcessError:
        return "unknown"
    return out.strip() or "unknown"


def directory_stats(directory: Path) -> tuple[int, int]:
    """Return ``(total_bytes, file_count)`` under ``directory``."""
    if not directory.is_dir():
        return 0, 0
    total_bytes = 0
    file_count = 0
    for path in directory.rglob("*"):
        if path.is_file():
            total_bytes += path.stat().st_size
            file_count += 1
    return total_bytes, file_count


def peak_rss_mb() -> float:
    """Return peak RSS in MiB across this process and its children."""
    self_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    child_kb = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    # Linux reports ru_maxrss in KiB; macOS reports bytes.
    divisor = 1024.0 * 1024.0 if sys.platform == "darwin" else 1024.0
    return round(max(self_kb, child_kb) / divisor, 2)


def process_cpu_seconds() -> float:
    """Return cumulative user+system CPU seconds (self + children)."""
    r_self = resource.getrusage(resource.RUSAGE_SELF)
    r_child = resource.getrusage(resource.RUSAGE_CHILDREN)
    return (
        r_self.ru_utime + r_self.ru_stime + r_child.ru_utime + r_child.ru_stime
    )


def run_benchmark(options: BenchmarkOptions | None = None) -> BenchmarkReport:
    """Run each stage in ``start..end`` and collect runtime metrics."""
    opts = options if options is not None else BenchmarkOptions()
    start_idx = STAGES.index(opts.start)
    end_idx = STAGES.index(opts.end)
    if start_idx > end_idx:
        msg = f"Start stage {opts.start!r} is after end stage {opts.end!r}"
        raise ValueError(msg)

    measurements: list[StageMeasurement] = []
    total_t0 = time.perf_counter()
    for stage in STAGES[start_idx : end_idx + 1]:
        cpu_before = process_cpu_seconds()
        wall_t0 = time.perf_counter()
        run_pipeline(
            PipelineOptions(
                sources_dir=opts.sources_dir,
                downloads_dir=opts.downloads_dir,
                stages_dir=opts.stages_dir,
                from_stage=stage,
                to_stage=stage,
                workers=opts.workers,
                source_ids=opts.source_ids,
            )
        )
        wall = round(time.perf_counter() - wall_t0, 4)
        cpu = round(max(0.0, process_cpu_seconds() - cpu_before), 4)
        dirname = STAGE_BY_NAME[stage].dirname
        out_bytes, file_count = directory_stats(opts.stages_dir / dirname)
        measurements.append(
            StageMeasurement(
                stage=stage,
                dirname=dirname,
                wall_seconds=wall,
                cpu_seconds=cpu,
                peak_rss_mb=peak_rss_mb(),
                output_bytes=out_bytes,
                file_count=file_count,
            )
        )

    total_wall = round(time.perf_counter() - total_t0, 4)
    sources = sorted(opts.source_ids) if opts.source_ids is not None else None
    return BenchmarkReport(
        timestamp_utc=datetime.now(UTC).isoformat(),
        python_version=platform.python_version(),
        platform=platform.platform(),
        git_rev=current_git_rev(),
        start=opts.start,
        end=opts.end,
        workers=opts.workers,
        sources=sources,
        total_wall_seconds=total_wall,
        stages=measurements,
    )


def write_benchmark_report(report: BenchmarkReport, path: Path) -> Path:
    """Serialize ``report`` to ``path`` as formatted JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(asdict(report), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point for reproducible pipeline benchmarking."""
    parser = argparse.ArgumentParser(
        description="Run reproducible stage-by-stage polmorfex benchmark."
    )
    parser.add_argument(
        "--sources-dir", type=Path, default=DEFAULT_SOURCES_DIR
    )
    parser.add_argument(
        "--downloads-dir", type=Path, default=DEFAULT_DOWNLOADS_DIR
    )
    parser.add_argument("--stages-dir", type=Path, default=DEFAULT_STAGES_DIR)
    parser.add_argument("--start", default="00a", choices=STAGES)
    parser.add_argument("--end", default="04", choices=STAGES)
    parser.add_argument("--workers", type=int, default=None)
    parser.add_argument("--source", action="append", dest="sources")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args(argv)

    source_ids = frozenset(args.sources) if args.sources else None
    report = run_benchmark(
        BenchmarkOptions(
            sources_dir=args.sources_dir,
            downloads_dir=args.downloads_dir,
            stages_dir=args.stages_dir,
            start=args.start,
            end=args.end,
            workers=args.workers,
            source_ids=source_ids,
        )
    )
    if args.output is not None:
        write_benchmark_report(report, args.output)
    else:
        sys.stdout.write(
            json.dumps(asdict(report), indent=2, ensure_ascii=False) + "\n"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
