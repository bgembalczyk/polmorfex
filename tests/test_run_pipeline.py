"""End-to-end tests of the pipeline runner."""

from typing import TYPE_CHECKING

import pytest

from polmorfex.pipeline import PipelineOptions, run_pipeline
from tests.test_helpers import create_fixture_sources, load_yaml_mapping

if TYPE_CHECKING:
    from pathlib import Path


def test_run_pipeline_executes_all_steps_end_to_end(tmp_path: Path) -> None:
    """``run_pipeline`` creates all stage summaries cleanly."""
    sources_dir, downloads_dir = create_fixture_sources(tmp_path / "data")
    stages_dir = tmp_path / "stages"

    result = run_pipeline(
        PipelineOptions(
            sources_dir=sources_dir,
            downloads_dir=downloads_dir,
            stages_dir=stages_dir,
            workers=1,
        )
    )

    assert tuple(result.stages) == (
        "00a",
        "00b",
        "00c",
        "01",
        "02",
        "03a",
        "03b",
        "03c",
        "03d",
    )
    assert all(
        stage.summary_path.is_file() for stage in result.stages.values()
    )

    assert result.parsed_sources.records > 0


def test_pipeline_selected_sources_and_resume(tmp_path: Path) -> None:
    """Export selected sources and resume the full stage range."""
    sources, downloads = create_fixture_sources(tmp_path / "data")
    stages = tmp_path / "stages"
    selected = frozenset({"morphynet"})
    result = run_pipeline(
        PipelineOptions(
            sources_dir=sources,
            downloads_dir=downloads,
            stages_dir=stages,
            workers=1,
            source_ids=selected,
            to_stage="00",
        )
    )
    assert tuple(result.stages) == ("00a", "00b", "00c")
    for stage in result.stages.values():
        summary = load_yaml_mapping(
            stage.summary_path.read_text(encoding="utf-8")
        )
        assert set(summary["tables"]) == selected
    resumed = run_pipeline(
        PipelineOptions(
            sources_dir=sources,
            downloads_dir=downloads,
            stages_dir=stages,
            workers=1,
            source_ids=selected,
            from_stage="01",
        )
    )
    assert tuple(resumed.stages) == (
        "01",
        "02",
        "03a",
        "03b",
        "03c",
        "03d",
    )
    with pytest.raises(ValueError, match="configuration mismatch"):
        run_pipeline(
            PipelineOptions(
                sources_dir=sources,
                downloads_dir=downloads,
                stages_dir=stages,
                workers=1,
                source_ids=frozenset({"sgjp"}),
                from_stage="01",
            )
        )
