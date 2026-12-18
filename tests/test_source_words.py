"""Tests for the native word-level source tables in Stage 00b."""

import json
from typing import TYPE_CHECKING

import yaml

from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from tests.test_base_lemmas_and_relations import _write_manifest

if TYPE_CHECKING:
    from pathlib import Path


def test_source_words_preserve_raw_token_and_metadata(tmp_path: Path) -> None:
    """Preserve unnormalized token spans from Stage 00a records."""
    sources = tmp_path / "sources"
    _write_manifest(sources / "texts" / "8tags", ["train.jsonl"], "git")
    raw = tmp_path / "raw"
    path = raw / "8tags" / "train.jsonl" / "records.tsv"
    path.parent.mkdir(parents=True)
    sentence = "Kot, @Konto Foo-bar."
    path.write_text(
        f"label\tsentence\tdataset\n4\t{json.dumps(sentence)}\t8tags\n",
        encoding="utf-8",
    )
    (raw / "SUMMARY.yaml").write_text(
        yaml.safe_dump(
            {
                "tables": {
                    "8tags": {
                        "train.jsonl": {
                            "records": {
                                "path": path.relative_to(raw).as_posix(),
                                "columns": ["label", "sentence", "dataset"],
                            }
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    opts = SourceWordsOptions(
        raw_dir=raw,
        sources_dir=sources,
        output_dir=tmp_path / "words",
        sources=("8tags",),
    )
    result = export_source_words(opts)
    table = result.summary_path.parent / "8tags" / "words.tsv"
    header, *lines = table.read_text(encoding="utf-8").splitlines()
    rows = [
        dict(zip(header.split("\t"), line.split("\t"), strict=True))
        for line in lines
    ]
    assert [row["word"] for row in rows] == [
        "Kot",
        ",",
        "@Konto",
        "Foo-bar",
        ".",
    ]
    assert all(
        row["label"] == "4" and row["source_row"] == "1" for row in rows
    )
    assert all(
        sentence[int(row["start"]) : int(row["end"])] == row["word"]
        for row in rows
    )
    assert result.records == len(rows)
    assert export_source_words(opts).records == len(rows)
    assert table.with_name("sample_words.tsv").is_file()
