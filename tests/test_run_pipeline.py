"""End-to-end tests of the pipeline runner."""

import subprocess
import sys
from dataclasses import replace
from typing import TYPE_CHECKING, cast

import pytest

from polmorfex.core.io import locked_roots
from polmorfex.core.paths import (
    RAW_SOURCES_DIRNAME,
    SOURCE_WORDS_DIRNAME,
    SUMMARY_FILENAME,
)
from polmorfex.pipeline import PipelineOptions, run_pipeline
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from tests.helpers import (
    create_fixture_sources,
    load_yaml_mapping,
    options,
)

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.merged_sources import MergedSources
    from polmorfex.pipeline.parsed_sources import ParsedSources
    from polmorfex.pipeline.source_words.exported_source import (
        ExportedSource,
    )


def test_run_pipeline_executes_all_steps_end_to_end(tmp_path: Path) -> None:
    """``run_pipeline`` creates all stage summaries cleanly."""
    sources_dir, downloads_dir = create_fixture_sources(tmp_path / "data")
    stages_dir = tmp_path / "stages"

    stages, _ = run_pipeline(
        PipelineOptions(
            sources_dir=sources_dir,
            downloads_dir=downloads_dir,
            stages_dir=stages_dir,
            workers=1,
        )
    )

    assert tuple(stages) == (
        "00a",
        "00b",
        "00c",
        "00d",
    )
    assert all(stage.summary_path.is_file() for stage in stages.values())

    assert cast("ParsedSources", stages["00c"]).records > 0
    assert cast("MergedSources", stages["00d"]).records > 0


def test_pipeline_selected_sources_and_resume(tmp_path: Path) -> None:
    """Export selected sources and resume the full stage range."""
    sources, downloads = create_fixture_sources(tmp_path / "data")
    stages = tmp_path / "stages"
    selected = frozenset({"morphynet"})
    results, _ = run_pipeline(
        PipelineOptions(
            sources_dir=sources,
            downloads_dir=downloads,
            stages_dir=stages,
            workers=1,
            source_ids=selected,
            to_stage="00b",
        )
    )
    assert tuple(results) == ("00a", "00b")
    for stage in results.values():
        summary = load_yaml_mapping(
            stage.summary_path.read_text(encoding="utf-8")
        )
        assert set(summary["tables"]) == selected
    resumed, _ = run_pipeline(
        PipelineOptions(
            sources_dir=sources,
            downloads_dir=downloads,
            stages_dir=stages,
            workers=1,
            source_ids=selected,
            from_stage="00c",
        )
    )
    assert tuple(resumed) == ("00c", "00d")
    with pytest.raises(ValueError, match="Missing Stage 00b sources: sgjp"):
        run_pipeline(
            PipelineOptions(
                sources_dir=sources,
                downloads_dir=downloads,
                stages_dir=stages,
                workers=1,
                source_ids=frozenset({"sgjp"}),
                from_stage="00c",
            )
        )


def test_interruption_preserves_old_stage_and_retry_cleans_work(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Retry after a partially written and abandoned generation."""
    opts = options(tmp_path)
    run_pipeline(opts)
    path = opts.stages_dir / SOURCE_WORDS_DIRNAME
    old = {
        file.relative_to(path): file.read_bytes()
        for file in path.rglob("*")
        if file.is_file()
    }
    original = RawSource.export_source

    def interrupted(
        raw: RawSource, root: Path, public: frozenset[str]
    ) -> ExportedSource:
        """Export a source, raising after the morphynet export."""
        result = original(raw, root, public)
        if raw.source == "morphynet":
            msg = "interrupted after writing a source"
            raise RuntimeError(msg)
        return result

    retry = replace(opts, from_stage="00b", to_stage="00b")
    with monkeypatch.context() as patch:
        patch.setattr(RawSource, "export_source", interrupted)
        with pytest.raises(RuntimeError, match="interrupted"):
            run_pipeline(retry)
    assert {
        file.relative_to(path): file.read_bytes()
        for file in path.rglob("*")
        if file.is_file()
    } == old
    pending = path.with_name(f".polmorfex-{path.name}-pending")
    assert not pending.exists()
    pending.mkdir()
    (pending / "abandoned.tsv").write_text("partial", encoding="utf-8")
    (path / "obsolete.tsv").write_text("old", encoding="utf-8")
    run_pipeline(retry)
    assert not pending.exists()
    assert {
        file.relative_to(path): file.read_bytes()
        for file in path.rglob("*")
        if file.is_file()
    } == old


def test_partial_standalone_export_preserves_other_sources(
    tmp_path: Path,
) -> None:
    """Preserve other sources in a partial export."""
    opts = options(tmp_path)
    run_pipeline(opts)
    path = opts.stages_dir / SOURCE_WORDS_DIRNAME
    unchanged = (path / "sgjp" / "records.tsv").read_bytes()
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=opts.stages_dir / RAW_SOURCES_DIRNAME,
            sources_dir=opts.sources_dir,
            output_dir=path,
            sources=("morphynet",),
        )
    )
    assert (path / "sgjp" / "records.tsv").read_bytes() == unchanged


def test_concurrent_process_cannot_write_into_locked_root(
    tmp_path: Path,
) -> None:
    """The pipeline lock also protects against another CLI process."""
    opts = options(tmp_path)
    opts.stages_dir.mkdir()
    with locked_roots([opts.stages_dir]):
        process = subprocess.run(  # noqa: S603
            [
                sys.executable,
                "-m",
                "polmorfex",
                "run",
                "--stages-dir",
                str(opts.stages_dir),
                "--sources-dir",
                str(opts.sources_dir),
                "--downloads-dir",
                str(opts.downloads_dir),
                "--to-stage",
                "00a",
                "--workers",
                "1",
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        assert process.returncode == 1
        assert "Pipeline directory is locked" in process.stderr
    run_pipeline(replace(opts, to_stage="00a"))
    assert (opts.stages_dir / RAW_SOURCES_DIRNAME / SUMMARY_FILENAME).is_file()
