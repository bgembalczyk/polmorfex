"""Stage 00b singleton-list deferral for nested-object sources."""

import json
from typing import TYPE_CHECKING

import pytest

from polmorfex.core.io import dump_yaml
from polmorfex.pipeline.singleton_lists import (
    UNWRAPPED_LISTS_KEY,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.pipeline.word_extraction import Record
from polmorfex.source_modules.plwordnet.constants import (
    PLWN_DC,
)
from tests.helpers import (
    DEFINED,
    TWO,
    load_yaml_mapping,
    us_rec,
    without_html,
    write_raw_jsonl,
)
from tests.helpers import (
    singleton_lists_write_manifest as write_manifest,
)

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.usefixtures("unlisted")
def test_stage00b_nested_objects_roundtrip_all_sources(tmp_path: Path) -> None:
    """Nested-object list columns flatten and reconstruct losslessly."""
    sources = tmp_path / "sources"
    for src in (
        "kaikki_enwiktionary",
        "kaikki_plwiktionary",
        "obserwatorium_uw",
    ):
        write_manifest(sources, src)

    en_record = {
        "word": "pies",
        "head_templates": [
            {
                "name": "pl-noun",
                "args": {"1": "m-anml", "2": "psa"},
            }
        ],
        "etymology_templates": [
            {"name": "inh", "args": {"1": "pl", "2": "sla-pro", "3": "*pьsъ"}},
            {"name": "empty", "args": {}},
        ],
        "senses": [
            {
                "tags": ["animate", "masculine", "animal-not-person"],
                "categories": [
                    {
                        "name": "Polish nouns",
                    }
                ],
                "form_of": [{"word": "piesek"}],
            },
        ],
        "dataset": "kaikki_enwiktionary",
    }
    pl_record = {
        "word": "kot",
        "senses": [
            {
                "glosses": ["zwierzę"],
                "categories": [
                    {"name": "rzeczowniki", "kind": "other", "source": "w"}
                ],
            },
        ],
        "dataset": "kaikki_plwiktionary",
    }
    uw_record = {
        "headword": "kot",
        "fields": [
            {
                "label": "Informacja słowotwórcza",
                "text": "x",
                "html": "<p>x</p>",
            }
        ],
        "senses": [
            {
                "fields": [
                    {"label": "Definicja", "text": "d", "html": "<p>d</p>"}
                ],
            },
        ],
        "tags": [{"label": "rzecz."}],
        "dataset": "obserwatorium_uw",
    }

    for src, fname, rec, jcols in (
        (
            "kaikki_enwiktionary",
            "en.jsonl.gz",
            en_record,
            ["word", "head_templates", "etymology_templates", "senses"],
        ),
        (
            "kaikki_plwiktionary",
            "pl.jsonl.gz",
            pl_record,
            ["word", "senses"],
        ),
        (
            "obserwatorium_uw",
            "uw.jsonl",
            uw_record,
            ["headword", "fields", "senses", "tags"],
        ),
    ):
        raw_dir = tmp_path / f"raw_{src}"
        out_dir = tmp_path / f"out_{src}"
        write_raw_jsonl(raw_dir, src, fname, [rec], json_columns=jcols)
        SourceWords.export(
            SourceWordsOptions(
                raw_dir=raw_dir,
                sources_dir=sources,
                output_dir=out_dir,
                sources=(src,),
            )
        )
        summary = load_yaml_mapping(
            (out_dir / "SUMMARY.yaml").read_text("utf-8")
        )
        table = summary["tables"][src][fname]["records"]
        read_back = list(
            Record.read(out_dir / table["path"], fname, "records", table)
        )
        assert len(read_back) == 1
        for col in jcols:
            expected = rec[col]
            if src == "obserwatorium_uw":
                expected = without_html(expected)
            assert json.loads(read_back[0].cells[col]) == expected


@pytest.mark.usefixtures("unlisted")
def test_stage00b_sparse_deferral_for_uw_and_plwordnet(
    tmp_path: Path,
) -> None:
    """UW defers sparse rows and plWordNet single relations."""
    sources = tmp_path / "sources"
    write_manifest(sources, "obserwatorium_uw")
    write_manifest(sources, "plwordnet")

    # Obserwatorium UW: sparse labeled html defers; active round-trips.
    uw_raw = tmp_path / "raw_uw"
    uw_out = tmp_path / "out_uw"
    write_raw_jsonl(
        uw_raw,
        "obserwatorium_uw",
        "uw.jsonl",
        [
            {
                "headword": "kot",
                "fields": [
                    {
                        "label": "Informacja o pochodzeniu jednostki",
                        "text": "x",
                        "html": "x",
                    }
                ],
                "senses": DEFINED,
                "dataset": "obserwatorium_uw",
            },
            {
                "headword": "pies",
                "fields": [{"label": "Wymowa", "text": "p", "html": "<p>p"}],
                "dataset": "obserwatorium_uw",
            },
        ],
        json_columns=["headword", "fields", "senses"],
    )
    uw_res = SourceWords.export(
        SourceWordsOptions(
            raw_dir=uw_raw,
            sources_dir=sources,
            output_dir=uw_out,
            sources=("obserwatorium_uw",),
        )
    )
    assert uw_res.records == 1
    assert uw_res.deferred == 1
    uw_sum = load_yaml_mapping((uw_out / "SUMMARY.yaml").read_text("utf-8"))
    uw_tbl = uw_sum["tables"]["obserwatorium_uw"]["uw.jsonl"]["records"]
    assert "fields.Wymowa.html" not in uw_tbl["columns"]
    uw_back = list(
        RawSource(
            uw_out,
            "obserwatorium_uw",
            uw_sum["tables"]["obserwatorium_uw"],
        ).records("records")
    )
    assert len(uw_back) == 1
    assert json.loads(uw_back[0].cells["headword"]) == "kot"

    # 4. plWordNet synsets: a relation with a note defers alone.
    wn_raw = tmp_path / "raw_wn"
    wn_out = tmp_path / "out_wn"
    syn_path = wn_raw / "plwordnet" / "synsets.jsonl"
    syn_path.parent.mkdir(parents=True, exist_ok=True)
    syn_records = [
        {
            "position": 1,
            "id": "plwn-syn-1",
            "record": {
                "tag": "Synset",
                "attributes": {
                    "id": "plwn-syn-1",
                    "ili": "i1",
                    "partOfSpeech": "n",
                },
                "children": [
                    {
                        "tag": "SynsetRelation",
                        "attributes": {
                            "target": "plwn-syn-2",
                            "relType": "hypernym",
                        },
                    }
                ],
            },
            "dataset": "plwordnet",
        },
        {
            "position": 2,
            "id": "plwn-syn-2",
            "record": {
                "tag": "Synset",
                "attributes": {
                    "id": "plwn-syn-2",
                    "ili": "i2",
                    "partOfSpeech": "n",
                },
                "children": [
                    {
                        "tag": "SynsetRelation",
                        "attributes": {
                            "target": "plwn-syn-1",
                            "relType": "other",
                            "note": "Export compatibility: rare",
                            f"{PLWN_DC}relation": "other",
                        },
                    },
                    {
                        "tag": "SynsetRelation",
                        "attributes": {
                            "target": "plwn-syn-1",
                            "relType": "hyponym",
                        },
                    },
                ],
            },
            "dataset": "plwordnet",
        },
    ]
    syn_path.write_text(
        "".join(
            json.dumps(rec, ensure_ascii=False) + "\n" for rec in syn_records
        ),
        encoding="utf-8",
    )
    entry_record = {
        "position": 1,
        "id": "plwn-ent-1",
        "written_form": "kot",
        "part_of_speech": "n",
        "record": {
            "tag": "LexicalEntry",
            "children": [
                {"tag": "Lemma"},
                *(
                    {
                        "tag": "Sense",
                        "attributes": {
                            "id": f"plwn-unt-{number}",
                            "synset": f"plwn-syn-{number}",
                        },
                    }
                    for number in (1, 2)
                ),
            ],
        },
        "dataset": "plwordnet",
    }
    (syn_path.parent / "lexical_entries.jsonl").write_text(
        json.dumps(entry_record) + "\n", encoding="utf-8"
    )
    (wn_raw / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "stage": "00a_raw_sources",
                "tables": {
                    "plwordnet": {
                        "wn.xml.gz": {
                            "lexical_entries": {
                                "path": "plwordnet/lexical_entries.jsonl",
                                "columns": list(entry_record),
                                "json_columns": ["record"],
                            },
                            "synsets": {
                                "path": "plwordnet/synsets.jsonl",
                                "rows": TWO,
                                "columns": [
                                    "position",
                                    "id",
                                    "record",
                                    "dataset",
                                ],
                                "json_columns": ["record"],
                            },
                        }
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    wn_res = SourceWords.export(
        SourceWordsOptions(
            raw_dir=wn_raw,
            sources_dir=sources,
            output_dir=wn_out,
            sources=("plwordnet",),
        )
    )
    assert wn_res.records == TWO + 1
    assert wn_res.deferred == 0
    wn_sum = load_yaml_mapping((wn_out / "SUMMARY.yaml").read_text("utf-8"))
    wn_tbl = wn_sum["tables"]["plwordnet"]["wn.xml.gz"]["synsets"]
    assert "record.children.attributes.note" not in wn_tbl["columns"]
    assert wn_tbl["deferred_synset_relations_file"]["rows"] == 1
    wn_back = list(
        RawSource(wn_out, "plwordnet", wn_sum["tables"]["plwordnet"]).records(
            "synsets"
        )
    )
    assert [row.cells["id"] for row in wn_back] == ["plwn-syn-1", "plwn-syn-2"]
    assert [
        [
            child["attributes"]["relType"]
            for child in json.loads(row.cells["record"])["children"]
        ]
        for row in wn_back
    ] == [["hypernym"], ["hyponym"]]


@pytest.mark.usefixtures("unlisted")
def test_stage00b_unwraps_new_singleton_lists_and_defers_multi(
    tmp_path: Path,
) -> None:
    """Kaikki EN/PL and UniSegments unwrap list columns and defer."""
    sources = tmp_path / "sources"
    for src in (
        "kaikki_enwiktionary",
        "kaikki_plwiktionary",
        "unisegments_metamorphosis",
    ):
        write_manifest(sources, src)

    # 1. Kaikki EN: categories.name is deferred regardless of length.
    en_raw = tmp_path / "raw_en_cat"
    en_out = tmp_path / "out_en_cat"
    write_raw_jsonl(
        en_raw,
        "kaikki_enwiktionary",
        "en.jsonl.gz",
        [
            {
                "word": "bez",
                "dataset": "kaikki_enwiktionary",
            },
            {
                "word": "kot",
                "categories": [{"name": "Polish nouns"}],
                "dataset": "kaikki_enwiktionary",
            },
            {
                "word": "pies",
                "categories": [
                    {"name": "Polish nouns"},
                    {"name": "Polish lemmas"},
                ],
                "dataset": "kaikki_enwiktionary",
            },
        ],
        json_columns=["word", "categories"],
    )
    en_res = SourceWords.export(
        SourceWordsOptions(
            raw_dir=en_raw,
            sources_dir=sources,
            output_dir=en_out,
            sources=("kaikki_enwiktionary",),
        )
    )
    assert en_res.records == 1
    assert en_res.deferred == TWO
    en_sum = load_yaml_mapping((en_out / "SUMMARY.yaml").read_text("utf-8"))
    en_tbl = en_sum["tables"]["kaikki_enwiktionary"]["en.jsonl.gz"]["records"]
    assert "categories.name" not in en_tbl["columns"]
    assert "categories.name" not in en_tbl.get(UNWRAPPED_LISTS_KEY, [])
    en_def = (
        (en_out / "deferred" / "kaikki_enwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    en_dhdr = en_def[0].split("\t")
    en_drows = [
        dict(zip(en_dhdr, ln.split("\t"), strict=True)) for ln in en_def[1:]
    ]
    assert [r["word"] for r in en_drows] == ['"kot"', '"pies"']
    assert [r["categories.name"] for r in en_drows] == [
        '["Polish nouns"]',
        '["Polish nouns","Polish lemmas"]',
    ]
    en_back = list(
        RawSource(
            en_out,
            "kaikki_enwiktionary",
            en_sum["tables"]["kaikki_enwiktionary"],
        ).records("records")
    )
    assert [json.loads(r.cells["word"]) for r in en_back] == ["bez"]

    # 2. Kaikki PL: etymology_texts unwraps; raw_tags always defers.
    pl_raw = tmp_path / "raw_pl_lists"
    pl_out = tmp_path / "out_pl_lists"
    write_raw_jsonl(
        pl_raw,
        "kaikki_plwiktionary",
        "pl.jsonl.gz",
        [
            {
                "word": "kot",
                "etymology_texts": ["prasł."],
                "dataset": "kaikki_plwiktionary",
            },
            {
                "word": "pies",
                "etymology_texts": ["a", "b"],
                "raw_tags": ["x", "y"],
                "dataset": "kaikki_plwiktionary",
            },
            {
                "word": "lis",
                "etymology_texts": ["prasł."],
                "raw_tags": ["pot."],
                "dataset": "kaikki_plwiktionary",
            },
        ],
        json_columns=["word", "etymology_texts", "raw_tags"],
    )
    pl_res = SourceWords.export(
        SourceWordsOptions(
            raw_dir=pl_raw,
            sources_dir=sources,
            output_dir=pl_out,
            sources=("kaikki_plwiktionary",),
        )
    )
    assert (pl_res.records, pl_res.deferred) == (1, TWO)
    pl_sum = load_yaml_mapping((pl_out / "SUMMARY.yaml").read_text("utf-8"))
    pl_tbl = pl_sum["tables"]["kaikki_plwiktionary"]["pl.jsonl.gz"]["records"]
    assert "raw_tags" not in pl_tbl["columns"]
    assert "raw_tags" not in pl_tbl[UNWRAPPED_LISTS_KEY]
    pl_lines = (
        (pl_out / "kaikki_plwiktionary" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    pl_row = dict(
        zip(pl_lines[0].split("\t"), pl_lines[1].split("\t"), strict=True)
    )
    assert pl_row["etymology_texts"] == '"prasł."'
    pl_back = list(
        RawSource(
            pl_out,
            "kaikki_plwiktionary",
            pl_sum["tables"]["kaikki_plwiktionary"],
        ).records("records")
    )
    assert json.loads(pl_back[0].cells["etymology_texts"]) == ["prasł."]

    # 3. UniSegments: single-token UD_feats unwrap; multi-token defers.
    us_raw = tmp_path / "raw_us_lists"
    us_out = tmp_path / "out_us_lists"

    write_raw_jsonl(
        us_raw,
        "unisegments_metamorphosis",
        "pol-Metamorphosis.useg",
        [
            us_rec("kot", "Case=Nom|Number=Sing"),
            us_rec("miałam", "Aspect=Imp||Clitic=Yes|Person=1"),
        ],
        json_columns=[],
    )
    us_res = SourceWords.export(
        SourceWordsOptions(
            raw_dir=us_raw,
            sources_dir=sources,
            output_dir=us_out,
            sources=("unisegments_metamorphosis",),
        )
    )
    assert us_res.records == 1
    assert us_res.deferred == 1
    us_sum = load_yaml_mapping((us_out / "SUMMARY.yaml").read_text("utf-8"))
    us_lines = (
        (us_out / "unisegments_metamorphosis" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    us_row = dict(
        zip(us_lines[0].split("\t"), us_lines[1].split("\t"), strict=True)
    )
    assert (us_row["case"], us_row["gender"]) == ("Nom", "")
    us_back = list(
        RawSource(
            us_out,
            "unisegments_metamorphosis",
            us_sum["tables"]["unisegments_metamorphosis"],
        ).records("records")
    )
    restored = json.loads(
        us_back[0].cells["annotation_json"].replace('\\"', '"')
    )
    assert restored["UD_feats"] == "Case=Nom|Number=Sing"
