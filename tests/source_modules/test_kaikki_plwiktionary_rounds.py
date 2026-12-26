"""Stage 00b round-trip tests of the kaikki_plwiktionary source."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.pipeline.form_cleanup import (
    DEDUPLICATED_LISTS_KEY,
    DICTIONARY_COLUMNS_KEY,
)
from polmorfex.pipeline.pl_cleanup import (
    PL_DEFERRED_KEY,
    PL_ETYMOLOGY_KEY,
    PL_FORMS_CLEANUP_KEY,
)
from polmorfex.pipeline.related_cleanup import (
    RELATED_KEY,
)
from polmorfex.pipeline.singleton_lists import (
    COMPACT_SENSE_INDEX_KEY,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from tests.helpers import TWO, load_yaml_mapping, write_raw_jsonl
from tests.helpers import (
    singleton_lists_write_manifest as write_manifest,
)

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_pl_stage1_round_trip(tmp_path: Path) -> None:
    """Verify PL sense ID hash, link dedup, and slot tag dedup."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_plwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "bez końca",
            "pos": "adv_phrase",
            "pos_title": "przysłówkowa",
            "etymology_links": [
                ["bez", "bez#bez (język polski)"],
                ["bez", "bez#bez (język polski)"],
                ["koniec", "koniec"],
            ],
            "forms": [
                {
                    "form": "bez końca",
                    "tags": [
                        "potential",
                        "rare",
                        "potential",
                        "rare",
                        "nominative",
                    ],
                    "sense_index": "1.1",
                }
            ],
            "senses": [
                {
                    "glosses": ["stale"],
                    "sense_index": "1.1",
                    "id": "pl-bez_końca-pl-adv_phrase-~TxGyYXK1",
                }
            ],
            "dataset": "kaikki_plwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_plwiktionary",
        "pl.jsonl.gz",
        records,
        json_columns=[
            "word",
            "pos",
            "pos_title",
            "etymology_links",
            "forms",
            "senses",
        ],
    )
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_plwiktionary",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    pl_tbl = summary["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    assert "senses.id.hash" in pl_tbl["columns"]
    assert pl_tbl[DEDUPLICATED_LISTS_KEY]["etymology_links"] == {
        "columns": ["etymology_links"],
        "affected_rows": 1,
        "removed_items": 1,
    }
    schema_lines = (
        (out / "kaikki_plwiktionary" / "forms_tags_schemas.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    assert json.loads(schema_lines[1].split("\t")[1]) == [
        ["potential", "rare", "nominative"]
    ]
    read_back = list(
        RawSource(
            out,
            "kaikki_plwiktionary",
            summary["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    assert json.loads(read_back[0].cells["pos"]) == "adv_phrase"
    assert json.loads(read_back[0].cells["senses"])[0]["id"] == (
        "pl-bez_końca-pl-adv_phrase-~TxGyYXK1"
    )
    assert json.loads(read_back[0].cells["etymology_links"]) == [
        ["bez", "bez#bez (język polski)"],
        ["koniec", "koniec"],
    ]
    assert json.loads(read_back[0].cells["forms"])[0]["tags"] == [
        "potential",
        "rare",
        "nominative",
    ]


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_pl_stage2_round_trip(tmp_path: Path) -> None:
    """Verify PL dicts, records_categories, and compact sense_index."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_plwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "kot",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "tags": ["animate"],
            "senses": [
                {
                    "glosses": ["zwierzę"],
                    "sense_index": "1.1",
                    "tags": ["colloquial"],
                    "topics": ["zoology"],
                    "categories": [
                        {"name": "Ssaki", "kind": "other", "source": "w"},
                        {"name": "Zwierzęta", "kind": "other", "source": "w"},
                    ],
                }
            ],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "zamek",
            "pos": "noun",
            "pos_title": "rzeczownik",
            "tags": ["animate"],
            "forms": [
                {"form": "zamku", "tags": ["genitive"], "sense_index": "2.1"}
            ],
            "senses": [
                {
                    "glosses": ["urządzenie"],
                    "sense_index": "2.1",
                }
            ],
            "dataset": "kaikki_plwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_plwiktionary",
        "pl.jsonl.gz",
        records,
        json_columns=["word", "pos", "pos_title", "tags", "forms", "senses"],
    )
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_plwiktionary",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    pl_tbl = summary["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    assert set(pl_tbl[DICTIONARY_COLUMNS_KEY]) == {
        "forms.form",
        "pos_title",
        "forms.tags",
        "tags",
    }
    assert pl_tbl[COMPACT_SENSE_INDEX_KEY] == {
        "column": "senses.sense_index",
        "default": "1.1",
        "suffix": ".1",
    }
    lines = (
        (out / "kaikki_plwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    hdr = lines[0].split("\t")
    rows = [dict(zip(hdr, ln.split("\t"), strict=True)) for ln in lines[1:]]
    assert [r["senses.sense_index"] for r in rows] == ["", "2"]
    read_back = list(
        RawSource(
            out,
            "kaikki_plwiktionary",
            summary["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    for rec, expected in zip(read_back, records, strict=True):
        assert json.loads(rec.cells["tags"]) == expected["tags"]
        assert json.loads(rec.cells["senses"]) == expected["senses"]
        if "forms" in expected:
            assert json.loads(rec.cells["forms"]) == expected["forms"]


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_pl_stage3_related_round_trip(tmp_path: Path) -> None:
    """Verify PL related normalization; collocations are dropped."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_plwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "Piotr",
            "pos": "name",
            "pos_title": "nazwa własna",
            "related": [
                {"word": "Piotrek", "sense_index": "1.1", "tags": ["noun"]},
                {"word": "Piotrowy", "tags": ["adjective"]},
                {"word": "Piotruś", "sense_index": "1-2", "tags": ["noun"]},
                {
                    "word": "pan Piotr • święty Piotr",
                    "sense_index": "1.1",
                },
                {"word": "zob. Piotrusia"},
                {"word": "Piotr"},
            ],
            "senses": [{"glosses": ["imię męskie"], "sense_index": "1.1"}],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "Jan",
            "pos": "name",
            "pos_title": "nazwa własna",
            "related": [
                {"word": "pan Jan • święty Jan", "sense_index": "1.1"}
            ],
            "senses": [{"glosses": ["imię męskie"], "sense_index": "1.1"}],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "Bielce",
            "pos": "name",
            "pos_title": "nazwa własna",
            "related": [
                {"word": "bielczanin"},
                {
                    "word": "Bielce • w Bielcach",
                    "sense_index": "1.1",
                    "tags": ["no-singulative"],
                },
            ],
            "senses": [{"glosses": ["miasto"], "sense_index": "1.1"}],
            "dataset": "kaikki_plwiktionary",
        },
        {
            "word": "Felikula",
            "pos": "name",
            "pos_title": "nazwa własna",
            "related": [
                {"word": "Felikulanka"},
                {
                    "word": "święta Felikula • dzień Felikuli",
                    "sense_index": "1",
                },
            ],
            "senses": [{"glosses": ["imię żeńskie"], "sense_index": "1.1"}],
            "dataset": "kaikki_plwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_plwiktionary",
        "pl.jsonl.gz",
        records,
        json_columns=["word", "pos", "pos_title", "related", "senses"],
    )
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_plwiktionary",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    pl_tbl = summary["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    for col in ("related.word", "related.sense_index", "related.tags"):
        assert col not in pl_tbl["columns"]
    rel_meta = pl_tbl[RELATED_KEY]
    expected_clean = 6
    assert rel_meta["rows"] == expected_clean
    assert rel_meta["dropped_collocations"] == len(records)
    assert not list(out.rglob("*collocation*"))
    assert rel_meta["kept_notes"] == {"self_references": 1}
    read_back = list(
        RawSource(
            out,
            "kaikki_plwiktionary",
            summary["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    assert json.loads(read_back[0].cells["related"]) == [
        {"word": "Piotrek", "sense_index": "1.1", "tags": ["noun"]},
        {"word": "Piotrowy", "tags": ["adjective"]},
        {"word": "Piotruś", "sense_index": "1-2", "tags": ["noun"]},
        {"word": "Piotr"},
    ]
    assert read_back[1].cells["related"] == ""
    assert json.loads(read_back[2].cells["related"]) == [
        {"word": "bielczanin"}
    ]
    assert json.loads(read_back[3].cells["related"]) == [
        {"word": "Felikulanka"}
    ]


@pytest.mark.usefixtures("unlisted")
def test_stage00b_kaikki_pl_stage4_round_trip(tmp_path: Path) -> None:
    """Verify PL form cleanup and etymology table extraction."""
    sources = tmp_path / "sources"
    write_manifest(sources, "kaikki_plwiktionary")
    records: list[dict[str, Any]] = [
        {
            "word": "Algieria",
            "pos": "name",
            "pos_title": "nazwa własna",
            "etymology_texts": ["z fr. Algérie"],
            "etymology_links": [
                ["Algiers", "Algiers#Algiers (język polski)"],
                ["Algérie", "Algérie"],
                ["fr.", "Słownik języka francuskiego"],
            ],
            "forms": [
                {
                    "form": "hamburgery^([potrzebne źródło])",
                    "tags": ["nominative"],
                    "sense_index": "1.1",
                },
                {
                    "form": "Algierii\nprzest. Algieryj",
                    "tags": ["genitive"],
                    "sense_index": "1.1",
                },
                {
                    "form": "Danii / przest. Danij",
                    "tags": ["genitive"],
                    "sense_index": "1.1",
                },
                {
                    "form": "Bycy / Byki mzw",
                    "tags": ["nominative"],
                    "sense_index": "1.1",
                },
                {
                    "form": "(tylko po „ku”) Krzeszowu",
                    "tags": ["dative"],
                    "sense_index": "1.1",
                },
            ],
            "senses": [{"glosses": ["państwo"], "sense_index": "1.1"}],
            "dataset": "kaikki_plwiktionary",
        },
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        "kaikki_plwiktionary",
        "pl.jsonl.gz",
        records,
        json_columns=[
            "word",
            "pos",
            "pos_title",
            "etymology_texts",
            "etymology_links",
            "forms",
            "senses",
        ],
    )
    out = tmp_path / "00b"
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("kaikki_plwiktionary",),
        )
    )
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    pl_tbl = summary["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    assert "etymology_texts" not in pl_tbl["columns"]
    assert "etymology_links" not in pl_tbl["columns"]
    assert pl_tbl[PL_ETYMOLOGY_KEY]["texts_file"]["rows"] == 1
    assert pl_tbl[PL_ETYMOLOGY_KEY]["links_file"]["rows"] == 1
    deferred = pl_tbl[PL_DEFERRED_KEY]
    assert deferred["etymology_links"]["reasons"] == {
        "link_without_language": TWO
    }
    assert deferred["forms"]["reasons"] == {"malformed_form": TWO}
    assert pl_tbl[PL_FORMS_CLEANUP_KEY]["citation_stripped"] == 1
    assert pl_tbl[PL_FORMS_CLEANUP_KEY]["newline_split"] == 1
    assert pl_tbl[PL_FORMS_CLEANUP_KEY]["slash_split"] == 1
    read_back = list(
        RawSource(
            out,
            "kaikki_plwiktionary",
            summary["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    assert json.loads(read_back[0].cells["etymology_texts"]) == [
        "z fr. Algérie"
    ]
    assert json.loads(read_back[0].cells["etymology_links"]) == [
        records[0]["etymology_links"][0]
    ]
    assert json.loads(read_back[0].cells["forms"]) == [
        {"form": "hamburgery", "tags": ["nominative"], "sense_index": "1.1"},
        {"form": "Algierii", "tags": ["genitive"], "sense_index": "1.1"},
        {
            "form": "Algieryj",
            "tags": ["genitive", "dated"],
            "sense_index": "1.1",
        },
        {"form": "Danii", "tags": ["genitive"], "sense_index": "1.1"},
        {"form": "Danij", "tags": ["genitive", "dated"], "sense_index": "1.1"},
    ]
