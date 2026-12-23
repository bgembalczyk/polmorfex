"""Tests of the sgjp source package."""

import json
from typing import TYPE_CHECKING

import pytest

from polmorfex.core.io import dump_yaml
from polmorfex.pipeline.sense_id import expand_row_values, split_id_columns_for
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.word_extraction import RawSource
from tests.test_helpers import load_yaml_mapping, write_manifest

if TYPE_CHECKING:
    from pathlib import Path


def test_sgjp_lemma_split_round_trip_and_errors(tmp_path: Path) -> None:
    """SGJP splits ``lemma:homonym`` and rejects malformed colons."""
    sources = tmp_path / "sources"
    write_manifest(sources / "lexical" / "sgjp", ["sgjp.tab"], "git")
    raw = tmp_path / "raw"
    sgjp_path = raw / "sgjp" / "records.jsonl"
    sgjp_path.parent.mkdir(parents=True)
    rows = [
        {"form": "kota", "lemma": "kot", "tag": "subst", "dataset": "sgjp"},
        {
            "form": "Abakanowicza",
            "lemma": "Abakanowicz:Sm1",
            "tag": "subst",
            "dataset": "sgjp",
        },
        {
            "form": "zrobi",
            "lemma": "zrobić:Vp~sę",
            "tag": "fin",
            "dataset": "sgjp",
        },
    ]
    sgjp_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    (raw / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "sgjp": {
                        "sgjp.tab": {
                            "records": {
                                "path": "sgjp/records.jsonl",
                                "columns": [
                                    "form",
                                    "lemma",
                                    "tag",
                                    "dataset",
                                ],
                                "json_columns": [],
                            }
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    out = tmp_path / "words"
    export_source_words(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=sources,
            output_dir=out,
            sources=("sgjp",),
        )
    )
    lines = (
        (out / "sgjp" / "records.tsv").read_text(encoding="utf-8").splitlines()
    )
    assert lines == [
        "form\tlemma\thomonym\ttag\tdataset",
        "kota\tkot\t\tsubst\tsgjp",
        "Abakanowicza\tAbakanowicz\tSm1\tsubst\tsgjp",
        "zrobi\tzrobić\tVp~sę\tfin\tsgjp",
    ]
    out_summary = load_yaml_mapping(
        (out / "SUMMARY.yaml").read_text(encoding="utf-8")
    )
    sgjp_tables = out_summary["tables"]["sgjp"]
    restored = list(RawSource(out, "sgjp", sgjp_tables).records("records"))
    assert [r.cells["lemma"] for r in restored] == [
        "kot",
        "Abakanowicz:Sm1",
        "zrobić:Vp~sę",
    ]
    assert all("homonym" not in r.cells for r in restored)

    specs = split_id_columns_for("sgjp", ["form", "lemma"])
    for bad in (":Sm1", "kot:", "a:b:c"):
        with pytest.raises(ValueError, match="lemma"):
            expand_row_values(
                ["form", "lemma"], {"form": "x", "lemma": bad}, specs
            )
