"""Stage 00b cleanup tests of the plwordnet source."""

import json
from typing import TYPE_CHECKING

from polmorfex.core.io import dump_yaml
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from tests.test_helpers import load_yaml_mapping
from tests.test_helpers import (
    singleton_lists_write_manifest as write_manifest,
)

if TYPE_CHECKING:
    from pathlib import Path


def test_stage00b_plwordnet_stage4_constants_id_and_strip(
    tmp_path: Path,
) -> None:
    """Drop plWordNet dataset/entry id and trim whitespace."""
    sources = tmp_path / "sources"
    write_manifest(sources, "plwordnet")
    raw_wn = tmp_path / "raw_wn"
    wn_out = tmp_path / "out_wn"
    ent_path = raw_wn / "plwordnet" / "lexical_entries.jsonl"
    ent_path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "position": 1,
        "id": "plwn-ent-1",
        "written_form": "budynkowy ",
        "part_of_speech": "a",
        "record": {
            "tag": "LexicalEntry",
            "children": [
                {
                    "tag": "Lemma",
                    "attributes": {
                        "writtenForm": "budynkowy ",
                        "partOfSpeech": "a",
                    },
                },
                {
                    "tag": "Sense",
                    "attributes": {"id": "plwn-unt-7", "synset": "plwn-syn-9"},
                    "children": [{"tag": "Example", "text": "  przykład\n"}],
                },
            ],
        },
        "dataset": "plwordnet",
    }
    syn_path = raw_wn / "plwordnet" / "synsets.jsonl"
    synset = {
        "position": 9,
        "id": "plwn-syn-9",
        "record": {
            "tag": "Synset",
            "attributes": {
                "id": "plwn-syn-9",
                "ili": "i1",
                "partOfSpeech": "a",
            },
            "children": [{"tag": "Definition", "text": " opis synsetu "}],
        },
        "dataset": "plwordnet",
    }
    ent_path.write_text(json.dumps(entry, ensure_ascii=False) + "\n", "utf-8")
    syn_path.write_text(json.dumps(synset, ensure_ascii=False) + "\n", "utf-8")
    (raw_wn / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "plwordnet": {
                        "wn.xml.gz": {
                            "lexical_entries": {
                                "path": "plwordnet/lexical_entries.jsonl",
                                "columns": list(entry),
                                "json_columns": ["record"],
                            },
                            "synsets": {
                                "path": "plwordnet/synsets.jsonl",
                                "columns": list(synset),
                                "json_columns": ["record"],
                            },
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    SourceWords.export(
        SourceWordsOptions(
            raw_dir=raw_wn,
            sources_dir=sources,
            output_dir=wn_out,
            sources=("plwordnet",),
        )
    )
    summary = load_yaml_mapping((wn_out / "SUMMARY.yaml").read_text("utf-8"))
    wn_tbls = summary["tables"]["plwordnet"]["wn.xml.gz"]
    le_meta = wn_tbls["lexical_entries"]
    syn_meta = wn_tbls["synsets"]
    assert "dataset" not in le_meta["columns"]
    assert "id" not in le_meta["columns"]
    assert le_meta["columns"] == ["written_form", "part_of_speech"]
    assert le_meta["constant_columns"] == {"dataset": "plwordnet"}
    assert le_meta["derived_template_columns"] == {
        "id": {"source": "position", "prefix": "plwn-ent-"}
    }
    assert le_meta["plwordnet_entries"]["unit_id_prefix"] == "plwn-unt-"
    assert "dataset" not in syn_meta["columns"]
    assert syn_meta["columns"] == ["id", "ili", "definition"]
    assert syn_meta["plwordnet_synsets"]["synset_id_prefix"] == "plwn-syn-"
    raw = RawSource(wn_out, "plwordnet", summary["tables"]["plwordnet"])
    le_back = next(iter(raw.records("lexical_entries")))
    syn_back = next(iter(raw.records("synsets")))
    assert le_back.cells["id"] == "plwn-ent-1"
    assert le_back.cells["dataset"] == "plwordnet"
    assert le_back.cells["written_form"] == "budynkowy"
    assert json.loads(le_back.cells["record"]) == {
        "children": [
            {"tag": "Lemma"},
            {
                "tag": "Sense",
                "attributes": {
                    "id": "plwn-unt-7",
                    "synset": "plwn-syn-9",
                },
                "children": [{"tag": "Example", "text": "przykład"}],
            },
        ]
    }
    assert syn_back.cells["id"] == "plwn-syn-9"
    assert syn_back.cells["position"] == "9"
    assert json.loads(syn_back.cells["record"]) == {
        "attributes": {"ili": "i1", "partOfSpeech": "a"},
        "children": [{"tag": "Definition", "text": "opis synsetu"}],
    }
