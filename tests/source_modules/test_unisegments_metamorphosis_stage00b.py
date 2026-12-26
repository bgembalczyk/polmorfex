"""Stage 00b cleanup tests of the unisegments_metamorphosis source."""

import json
from typing import TYPE_CHECKING

import pytest

from polmorfex.pipeline.singleton_lists import (
    SPARSE_COLUMNS_KEY,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.source_modules.unisegments_metamorphosis.cleanup import (
    COMPACT_COLUMNS,
)
from tests.helpers import load_yaml_mapping, us_rec, write_raw_jsonl
from tests.helpers import (
    singleton_lists_write_manifest as write_manifest,
)

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.usefixtures("unlisted")
def test_stage00b_unisegments_keeps_rare_ud_feats_active(
    tmp_path: Path,
) -> None:
    """Rare UD features share ``other_feats`` instead of deferring."""
    sources = tmp_path / "sources"
    write_manifest(sources, "unisegments_metamorphosis")
    feats = {
        "kot": "Case=Nom|Number=Sing",
        "między": "AdpType=Prep",
        "jako": "ConjType=Pred",
        "nasze": "Number[psor]=Plur|Poss=Yes",
        "widać": "VerbType=Quasi",
        "obaj": "NumForm=Word",
        "kilka": "NumType=Card",
        "nich": "PrepCase=Pre|Variant=Long",
        "byś": "Clitic=Yes",
    }
    write_raw_jsonl(
        tmp_path / "raw",
        "unisegments_metamorphosis",
        "pol-Metamorphosis.useg",
        [us_rec(form, value) for form, value in feats.items()],
        json_columns=[],
    )
    out = tmp_path / "00b"
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("unisegments_metamorphosis",),
        )
    )
    assert (result.records, result.deferred) == (len(feats), 0)

    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["unisegments_metamorphosis"][
        "pol-Metamorphosis.useg"
    ]["records"]
    assert table["columns"] == list(COMPACT_COLUMNS)
    assert table["json_columns"] == []
    assert SPARSE_COLUMNS_KEY not in table
    lines = (
        (out / "unisegments_metamorphosis" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    others = [line.split("\t")[-1] for line in lines[1:]]
    assert others == ["", *list(feats.values())[1:]]

    raw_00b = RawSource(
        out,
        "unisegments_metamorphosis",
        summary["tables"]["unisegments_metamorphosis"],
    )
    restored = {
        record.cells["form"]: json.loads(
            record.cells["annotation_json"].replace('\\"', '"')
        )["UD_feats"]
        for record in raw_00b.records("records")
    }
    assert restored == feats
