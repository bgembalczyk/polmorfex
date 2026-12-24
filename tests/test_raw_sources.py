"""Tests for the source-native Stage 00a exports."""

import gzip
from typing import TYPE_CHECKING

from polmorfex.core.source_flags import SPECS_BY_ID, SourceSpec
from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    export_raw_sources,
)
from polmorfex.pipeline.run_manifest import source_fingerprints
from polmorfex.sources import discover_manifests
from tests.test_helpers import (
    read_jsonl,
    write_manifest,
    write_reference_source,
)

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def test_raw_export_preserves_native_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Export all JSON fields and all native dictionary columns."""
    monkeypatch.setitem(SPECS_BY_ID, "demo", SourceSpec.of("demo"))
    sources = tmp_path / "sources"
    lexical = sources / "lexical"
    write_manifest(lexical / "sgjp", ["dict.tab.gz"], "git")
    with gzip.open(
        lexical / "sgjp" / "dict.tab.gz", "wt", encoding="utf-8"
    ) as handle:
        handle.write(
            "#<COPYRIGHT>\nCopyright line\n#</COPYRIGHT>\n"
            "Kota\tkot:1\tsubst\tnazwa_pospolita\tdaw.\n"
            "kot\tkot\tsubst\n"
        )
    write_manifest(lexical / "demo", ["entries.jsonl"], "git")
    entries = lexical / "demo" / "entries.jsonl"
    entries.write_text(
        '{"word":"Kot","senses":[{"definition":"zwierzę",'
        '"example":"Kot śpi."}]}\n'
        '{"word":"pies","optional":null}\n',
        encoding="utf-8",
    )
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources,
            output_dir=tmp_path / "raw",
            workers=1,
            source_ids=frozenset({"sgjp", "demo"}),
        )
    )
    assert result.sources == len(list(lexical.iterdir()))
    root = result.summary_path.parent
    morfeusz = root / "sgjp"
    row = read_jsonl(morfeusz / "records.jsonl")[0]
    assert row["lemma"] == "kot:1"
    assert row["name_category"] == "nazwa_pospolita"
    assert read_jsonl(morfeusz / "records.jsonl")[1]["qualifier"] == ""
    assert not (morfeusz / "comments.jsonl").exists()
    forms = [row["form"] for row in read_jsonl(morfeusz / "records.jsonl")]
    assert forms == ["Kota", "kot"]
    rows = read_jsonl(root / "demo" / "records.jsonl")
    assert rows[0]["senses"][0]["example"] == "Kot śpi."
    assert "optional" not in rows[0]
    assert rows[1]["optional"] is None


def test_reference_files_are_not_exported(tmp_path: Path) -> None:
    """Licenses, READMEs and PDFs are checked by ``verify`` only."""
    sources = write_reference_source(tmp_path)
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources, output_dir=tmp_path / "raw", workers=1
        )
    )
    root = result.summary_path.parent / "sgjp"
    assert sorted(path.name for path in root.iterdir()) == [
        "records.jsonl",
        "sample_records.jsonl",
    ]


def test_run_manifest_fingerprints_skip_reference_files(
    tmp_path: Path,
) -> None:
    """Inputs that Stage 00a does not read are not fingerprinted."""
    sources = write_reference_source(tmp_path)
    prints = source_fingerprints(
        discover_manifests(sources), tmp_path / "downloads"
    )
    assert list(prints) == ["sgjp/dict.tsv"]
