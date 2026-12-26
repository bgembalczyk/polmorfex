"""Stage 00b cleanup tests of the wiktionary_affixes source."""

from typing import TYPE_CHECKING

import pytest

from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from tests.helpers import load_yaml_mapping, write_raw_jsonl
from tests.helpers import (
    singleton_lists_write_manifest as write_manifest,
)

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.usefixtures("unlisted")
def test_stage00b_wiktionary_affixes_cleanup_and_split(
    tmp_path: Path,
) -> None:
    """Clean Wiktionary affix placeholders, ellipsis, and split."""
    sources = tmp_path / "sources"
    write_manifest(sources, "wiktionary_prefixes")
    write_manifest(sources, "wiktionary_suffixes")
    pref_rows = [
        {
            "prefix": "arcy-",
            "variants": "-",
            "meaning_en": "arch-",
            "meaning_pl": "…wskazujący na zwierzchnictwo",
            "source_languages": "-",
            "etymology_pl": "-",
            "examples": "arcymistrz",
            "sources": "en,pl",
            "dataset": "wiktionary_prefixes",
        },
    ]
    suff_rows = [
        {
            "suffix": "-owy",
            "kind": "suffix",
            "variants": "-",
            "meaning_en": "relating to",
            "meaning_pl": "… tworzący przymiotniki",
            "source_languages": "-",
            "etymology_pl": "< (1.2) test",
            "examples": "domowy",
            "sources": "en,pl",
            "dataset": "wiktionary_suffixes",
        },
        {
            "suffix": "-a",
            "kind": "suffix_form",
            "variants": "-",
            "meaning_en": "noun form of -ek",
            "meaning_pl": "-",
            "source_languages": "-",
            "etymology_pl": "-",
            "examples": "-",
            "sources": "en",
            "dataset": "wiktionary_suffixes",
        },
    ]
    pref_cols = list(pref_rows[0])
    suff_cols = list(suff_rows[0])
    write_raw_jsonl(
        tmp_path / "raw_pref",
        "wiktionary_prefixes",
        "prefixes.tsv",
        pref_rows,
        json_columns=[],
    )
    write_raw_jsonl(
        tmp_path / "raw_suff",
        "wiktionary_suffixes",
        "suffixes.tsv",
        suff_rows,
        json_columns=[],
    )
    assert pref_cols[0] == "prefix"
    assert suff_cols[0] == "suffix"
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw_pref",
            sources_dir=sources,
            output_dir=out,
            sources=("wiktionary_prefixes",),
        )
    )
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw_suff",
            sources_dir=sources,
            output_dir=out,
            sources=("wiktionary_suffixes",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    pref_meta = summary["tables"]["wiktionary_prefixes"]["prefixes.tsv"][
        "records"
    ]
    assert pref_meta["constant_columns"] == {"dataset": "wiktionary_prefixes"}
    expected_placeholders = 3
    assert (
        pref_meta["empty_placeholders"]["replaced_cells"]
        == expected_placeholders
    )
    assert pref_meta["text_cleanup"]["leading_ellipsis_stripped"] == 1
    pref_back = list(
        RawSource(
            out,
            "wiktionary_prefixes",
            summary["tables"]["wiktionary_prefixes"],
        ).records("records")
    )
    assert pref_back[0].cells["dataset"] == "wiktionary_prefixes"
    assert pref_back[0].cells["variants"] == ""
    assert pref_back[0].cells["meaning_pl"] == "wskazujący na zwierzchnictwo"

    suff_tables = summary["tables"]["wiktionary_suffixes"]["suffixes.tsv"]
    assert suff_tables["records"]["rows"] == 1
    assert suff_tables["suffix_forms"]["rows"] == 1
    assert suff_tables["suffix_forms"]["columns"] == ["suffix", "meaning_en"]
    assert suff_tables["suffix_forms"]["constant_columns"] == {
        "dataset": "wiktionary_suffixes",
        "kind": "suffix_form",
        "sources": "en",
    }
    assert suff_tables["records"]["text_cleanup"] == {
        "leading_ellipsis_stripped": 1,
    }
    suff_src = RawSource(
        out, "wiktionary_suffixes", summary["tables"]["wiktionary_suffixes"]
    )
    rec_back = list(suff_src.records("records"))
    sf_back = list(suff_src.records("suffix_forms"))
    assert rec_back[0].cells["meaning_pl"] == "tworzący przymiotniki"
    assert rec_back[0].cells["etymology_pl"] == "< (1.2) test"
    assert sf_back[0].cells["suffix"] == "-a"
    assert sf_back[0].cells["kind"] == "suffix_form"
    assert sf_back[0].cells["sources"] == "en"
    assert sf_back[0].cells["dataset"] == "wiktionary_suffixes"
