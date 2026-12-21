"""Tests for the reproducible pipeline benchmark runner (AUD-22)."""

import json
from typing import TYPE_CHECKING

import pytest

from polmorfex.pipeline.benchmark import (
    BenchmarkOptions,
    run_benchmark,
    write_benchmark_report,
)
from tests.test_base_lemmas_and_relations import create_fixture_sources

if TYPE_CHECKING:
    from pathlib import Path


def test_run_benchmark_on_deterministic_fixture(tmp_path: Path) -> None:
    """Benchmark runner measures every stage and writes valid JSON."""
    sources_dir, downloads_dir = create_fixture_sources(tmp_path / "data")
    stages_dir = tmp_path / "stages"

    report = run_benchmark(
        BenchmarkOptions(
            sources_dir=sources_dir,
            downloads_dir=downloads_dir,
            stages_dir=stages_dir,
            start="00a",
            end="04",
            workers=1,
            source_ids=frozenset({"sgjp", "morphynet"}),
        )
    )
    assert [item.stage for item in report.stages] == [
        "00a",
        "00b",
        "00c",
        "01",
        "02",
        "03a",
        "03b",
        "03c",
        "03d",
        "04",
    ]
    assert report.sources == ["morphynet", "sgjp"]
    assert report.total_wall_seconds >= 0.0
    for item in report.stages:
        assert item.wall_seconds >= 0.0
        assert item.cpu_seconds >= 0.0
        assert item.peak_rss_mb > 0.0
        assert item.file_count > 0
        assert item.output_bytes > 0

    out_path = tmp_path / "bench" / "report.json"
    write_benchmark_report(report, out_path)
    loaded = json.loads(out_path.read_text(encoding="utf-8"))
    assert loaded["start"] == "00a"
    assert loaded["end"] == "04"
    assert len(loaded["stages"]) == len(report.stages)


def test_run_benchmark_rejects_inverted_range(tmp_path: Path) -> None:
    """Benchmark runner rejects start stages after end stages."""
    with pytest.raises(ValueError, match="after end stage"):
        run_benchmark(
            BenchmarkOptions(
                stages_dir=tmp_path / "stages",
                start="04",
                end="01",
            )
        )
