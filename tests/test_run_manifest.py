"""Tests for managed stage provenance and interruption recovery."""

import subprocess
import sys
from dataclasses import replace
from typing import TYPE_CHECKING, cast

import pytest

from polmorfex.core.io import (
    RUN_MANIFEST_FILENAME,
    dump_yaml,
    load_yaml,
    locked_roots,
)
from polmorfex.core.paths import (
    PARSED_SOURCES_DIRNAME,
    RAW_SOURCES_DIRNAME,
    SOURCE_WORDS_DIRNAME,
    WORDS_DIRNAME,
)
from polmorfex.pipeline import source_words
from polmorfex.pipeline.constants import STAGES
from polmorfex.pipeline.run_manifest import (
    CODE_GROUPS,
    PACKAGE,
    code_fingerprint,
    stage_parameters,
)
from polmorfex.pipeline.run_manifest import dataclasses as manifest_dataclasses
from polmorfex.pipeline.runner import (
    PipelineOptions,
    run_pipeline,
)
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.words import WordsOptions
from tests.test_base_lemmas_and_relations import create_fixture_sources

if TYPE_CHECKING:
    from pathlib import Path
    from typing import Any

    from _typeshed import DataclassInstance

    from polmorfex.pipeline.word_extraction import RawSource


def options(tmp_path: Path) -> PipelineOptions:
    """Create a tiny, two-source managed pipeline."""
    sources, downloads = create_fixture_sources(tmp_path / "data")
    return PipelineOptions(
        sources_dir=sources,
        downloads_dir=downloads,
        stages_dir=tmp_path / "stages",
        workers=1,
        source_ids=frozenset({"morphynet", "sgjp"}),
        to_stage="01",
    )


def manifest(opts: PipelineOptions, name: str) -> dict[str, Any]:
    """Read the execution manifest of a completed stage."""
    return cast(
        "dict[str, Any]",
        load_yaml(
            (opts.stages_dir / name / RUN_MANIFEST_FILENAME).read_text(
                encoding="utf-8"
            )
        ),
    )


def morphynet(opts: PipelineOptions) -> Path:
    """Return the path to the small derivational source."""
    return (
        opts.sources_dir / "lexical" / "morphynet" / "pol.derivational.v1.tsv"
    )


def test_stage_manifest_records_dependencies_and_hashes(
    tmp_path: Path,
) -> None:
    """Record complete identity and survive identical rebuilds."""
    opts = options(tmp_path)
    run_pipeline(opts)
    raw = manifest(opts, RAW_SOURCES_DIRNAME)
    parsed = manifest(opts, PARSED_SOURCES_DIRNAME)
    words = manifest(opts, WORDS_DIRNAME)
    assert raw["state"] == "complete"
    assert raw["schema_version"] == 1
    assert set(raw["sources"]) == {"morphynet", "sgjp"}
    assert raw["source_files"].keys() == {
        "morphynet/pol.derivational.v1.tsv",
        "sgjp/sgjp-20261115.tab.gz",
    }
    assert parsed["dependencies"] == {
        "00b": manifest(opts, SOURCE_WORDS_DIRNAME)["fingerprint"]
    }
    assert words["dependencies"] == {"00c": parsed["fingerprint"]}
    assert {"words.tsv", "SUMMARY.yaml", "sample_words.tsv"} <= words[
        "outputs"
    ].keys()
    run_pipeline(replace(opts, from_stage="00c", to_stage="00c"))
    assert (
        manifest(opts, PARSED_SOURCES_DIRNAME)["fingerprint"]
        == parsed["fingerprint"]
    )
    run_pipeline(replace(opts, from_stage="02", to_stage="02"))


def test_changed_source_invalidates_transitive_results(tmp_path: Path) -> None:
    """Detect changed content and stale descendants for equal IDs."""
    opts = options(tmp_path)
    run_pipeline(opts)
    old_words = manifest(opts, WORDS_DIRNAME)
    with morphynet(opts).open("a", encoding="utf-8") as handle:
        handle.write("kot\tkotek\tN\tN\tek\tsuffix\n")
    with pytest.raises(ValueError, match="Stage 00a source changed"):
        run_pipeline(replace(opts, from_stage="02", to_stage="02"))
    run_pipeline(replace(opts, to_stage="00c"))
    with pytest.raises(ValueError, match="Stale Stage 01: dependencies"):
        run_pipeline(replace(opts, from_stage="02", to_stage="02"))
    assert manifest(opts, WORDS_DIRNAME) == old_words
    run_pipeline(replace(opts, from_stage="01", to_stage="02"))


@pytest.mark.parametrize(
    "problem", ["missing", "modified", "extra", "manifest"]
)
def test_corrupt_output_blocks_resume(tmp_path: Path, problem: str) -> None:
    """Reject damaged or additional stage files."""
    opts = options(tmp_path)
    run_pipeline(opts)
    path = opts.stages_dir / PARSED_SOURCES_DIRNAME
    table = path / "morphynet" / "entries.parquet"
    if problem == "missing":
        table.unlink()
    elif problem == "modified":
        original = table.read_bytes()
        table.write_bytes(b"!" + original[1:])
    elif problem == "extra":
        (path / "stale.tsv").write_text("old", encoding="utf-8")
    else:
        record = manifest(opts, PARSED_SOURCES_DIRNAME)
        record["state"] = "running"
        (path / RUN_MANIFEST_FILENAME).write_text(
            dump_yaml(record), encoding="utf-8"
        )
    with pytest.raises(ValueError, match="Stage 00c"):
        run_pipeline(replace(opts, from_stage="01"))


def test_changed_code_and_parameters_block_resume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Require matching code and semantic parameters."""
    opts = options(tmp_path)
    run_pipeline(opts)
    original_code = code_fingerprint
    with monkeypatch.context() as patch:
        patch.setattr(
            manifest_dataclasses,
            "code_fingerprint",
            lambda stage: "changed" if stage == "01" else original_code(stage),
        )
        with pytest.raises(ValueError, match="Stage 01: code mismatch"):
            run_pipeline(replace(opts, from_stage="02", to_stage="02"))
    original_parameters = stage_parameters

    def changed(options: DataclassInstance) -> dict[str, object]:
        result = original_parameters(options)
        if isinstance(options, WordsOptions):
            result["sample_modulus"] = 999
        return result

    monkeypatch.setattr(manifest_dataclasses, "stage_parameters", changed)
    with pytest.raises(ValueError, match="Stage 01: parameters mismatch"):
        run_pipeline(replace(opts, from_stage="02", to_stage="02"))


def test_changed_source_manifest_blocks_resume(tmp_path: Path) -> None:
    """Detect manifest changes even when input bytes match."""
    opts = options(tmp_path)
    run_pipeline(opts)
    path = morphynet(opts).parent / "SOURCE.yaml"
    with path.open("a", encoding="utf-8") as handle:
        handle.write("# updated source version\n")
    with pytest.raises(ValueError, match="00a: source_manifests mismatch"):
        run_pipeline(replace(opts, from_stage="02", to_stage="02"))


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
    original = source_words.functions.export_source

    def interrupted(
        root: Path, public: frozenset[str], raw: RawSource
    ) -> tuple[str, dict[str, dict[str, dict[str, Any]]], int, int]:
        result = original(root, public, raw)
        if raw.source == "morphynet":
            msg = "interrupted after writing a source"
            raise RuntimeError(msg)
        return result

    retry = replace(opts, from_stage="00b", to_stage="00b")
    with monkeypatch.context() as patch:
        patch.setattr(source_words.functions, "export_source", interrupted)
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
    assert not (path / "obsolete.tsv").exists()
    assert (path / RUN_MANIFEST_FILENAME).read_bytes() == old[
        next(key for key in old if key.name == RUN_MANIFEST_FILENAME)
    ]


def test_partial_standalone_export_preserves_other_sources(
    tmp_path: Path,
) -> None:
    """Preserve other sources and discard old managed provenance."""
    opts = options(tmp_path)
    run_pipeline(opts)
    path = opts.stages_dir / SOURCE_WORDS_DIRNAME
    unchanged = (path / "sgjp" / "records.tsv").read_bytes()
    export_source_words(
        SourceWordsOptions(
            raw_dir=opts.stages_dir / RAW_SOURCES_DIRNAME,
            sources_dir=opts.sources_dir,
            output_dir=path,
            sources=("morphynet",),
        )
    )
    assert (path / "sgjp" / "records.tsv").read_bytes() == unchanged
    assert not (path / RUN_MANIFEST_FILENAME).exists()
    with pytest.raises(ValueError, match="00b has no valid run manifest"):
        run_pipeline(replace(opts, from_stage="00c"))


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
                "--all-sources",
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
    assert (
        opts.stages_dir / RAW_SOURCES_DIRNAME / RUN_MANIFEST_FILENAME
    ).is_file()


def test_package_root_points_at_the_project() -> None:
    """Pin ``PACKAGE`` at the project tree root after the split."""
    assert PACKAGE.name == "polmorfex"
    assert (PACKAGE.parents[1] / "pyproject.toml").is_file()


def test_code_group_keys_match_stages() -> None:
    """``CODE_GROUPS`` keys equal ``STAGES`` in the same order."""
    assert tuple(CODE_GROUPS) == STAGES


def test_every_code_group_entry_exists() -> None:
    """Each ``CODE_GROUPS`` entry must resolve inside ``pipeline/``."""
    for names in CODE_GROUPS.values():
        for name in names:
            assert (PACKAGE / "pipeline" / name).exists(), name
