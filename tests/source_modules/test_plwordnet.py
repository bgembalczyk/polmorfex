"""Tests of the plwordnet source package."""

from typing import TYPE_CHECKING

import pytest

from tests.test_helpers import export_wordnet_xml, read_jsonl

if TYPE_CHECKING:
    from pathlib import Path

import gzip
import json
from typing import TYPE_CHECKING

from polmorfex.pipeline.lifted_tables import (
    Lift,
    lifted_columns,
    original_columns,
)
from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words import Normalized
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.pipeline.word_extraction import extract_words
from polmorfex.readers import Entry
from polmorfex.source_modules.plwordnet.constants import PLWN_SKIP
from tests.test_helpers import (
    DC,
    ENTRY,
    SYNSET,
    load_yaml_mapping,
    staged,
)

if TYPE_CHECKING:
    from pathlib import Path


def test_plwordnet_reads_lemmas_qualifiers_and_relations(
    tmp_path: Path,
) -> None:
    """Read lemmas, diminutives and relations from WN-LMF XML."""
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<LexicalResource xmlns:dc="https://globalwordnet.github.io/schemas/dc/">'
        '<Lexicon id="plwn" language="pl" version="5.0">'
        '<LexicalEntry id="plwn-ent-1">'
        '<Lemma writtenForm="kot" partOfSpeech="n"/>'
        '<Sense id="plwn-unt-1" synset="plwn-syn-1">'
        '<SenseRelation target="plwn-unt-3" relType="has_diminutive"/>'
        '<SenseRelation target="plwn-unt-4" relType="derivation"/>'
        '<SenseRelation target="plwn-unt-5" relType="anto_gradable"/>'
        "</Sense>"
        "</LexicalEntry>"
        '<LexicalEntry id="plwn-ent-2">'
        '<Lemma writtenForm="kocur" partOfSpeech="n"/>'
        '<Sense id="plwn-unt-2" synset="plwn-syn-1"/>'
        "</LexicalEntry>"
        '<LexicalEntry id="plwn-ent-3">'
        '<Lemma writtenForm="kotek" partOfSpeech="n"/>'
        '<Sense id="plwn-unt-3" synset="plwn-syn-2">'
        '<SenseRelation target="plwn-unt-1" relType="diminutive"/>'
        "</Sense>"
        "</LexicalEntry>"
        '<LexicalEntry id="plwn-ent-4">'
        '<Lemma writtenForm="koci" partOfSpeech="a"/>'
        '<Sense id="plwn-unt-4" synset="plwn-syn-3">'
        '<SenseRelation target="plwn-unt-1" relType="derivation"/>'
        "</Sense>"
        "</LexicalEntry>"
        '<LexicalEntry id="plwn-ent-5">'
        '<Lemma writtenForm="pies" partOfSpeech="n"/>'
        '<Sense id="plwn-unt-5" synset="plwn-syn-4">'
        '<SenseRelation target="plwn-unt-1" relType="anto_gradable"/>'
        "</Sense>"
        "</LexicalEntry>"
        '<LexicalEntry id="plwn-ent-6">'
        '<Lemma writtenForm="ssak" partOfSpeech="n"/>'
        '<Sense id="plwn-unt-6" synset="plwn-syn-5"/>'
        "</LexicalEntry>"
        '<LexicalEntry id="plwn-ent-7">'
        '<Lemma writtenForm="CZASOWNIK" partOfSpeech="v"/>'
        '<Sense id="plwn-unt-7" synset="plwn-syn-6"/>'
        "</LexicalEntry>"
        '<LexicalEntry id="plwn-ent-8">'
        '<Lemma writtenForm="kot\u00a0domowy" partOfSpeech="n"/>'
        '<Sense id="plwn-unt-8" synset="plwn-syn-1"/>'
        "</LexicalEntry>"
        '<Synset id="plwn-syn-1" ili="" partOfSpeech="n">'
        '<SynsetRelation target="plwn-syn-5" relType="hypernym"/>'
        "</Synset>"
        '<Synset id="plwn-syn-2" ili="" partOfSpeech="n"/>'
        '<Synset id="plwn-syn-3" ili="" partOfSpeech="a"/>'
        '<Synset id="plwn-syn-4" ili="" partOfSpeech="n"/>'
        '<Synset id="plwn-syn-5" ili="" partOfSpeech="n">'
        '<SynsetRelation target="plwn-syn-1" relType="hyponym"/>'
        '<SynsetRelation target="plwn-syn-6" relType="hyponym"/>'
        "</Synset>"
        '<Synset id="plwn-syn-6" ili="" partOfSpeech="v">'
        '<SynsetRelation target="plwn-syn-5" relType="hypernym"/>'
        "</Synset>"
        "</Lexicon></LexicalResource>"
    )
    path = tmp_path / "plwordnet.xml.gz"
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        handle.write(xml)
    entries = staged("plwordnet", (path,), tmp_path)
    words = [entry for entry in entries if entry.form]
    links = [link for entry in entries for link in entry.links]
    assert words == [
        Entry("kot", "kot", "N"),
        Entry("kocur", "kocur", "N"),
        Entry("kotek", "kotek", "N", qualifiers="zdrobn."),
        Entry("koci", "koci", "J"),
        Entry("pies", "pies", "N"),
        Entry("ssak", "ssak", "N"),
    ]
    # The synset of the skipped headword stays, without a word.
    summary = load_yaml_mapping((tmp_path / "native/SUMMARY.yaml").read_text())
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    raw = RawSource(
        tmp_path / "native", "plwordnet", summary["tables"]["plwordnet"]
    )
    rows = Row.read(extract_words(raw, scratch))
    assert "plwn-syn-6" in {
        sense.id
        for entry, _ in Normalized.normalize_words("plwordnet", rows)
        for sense in entry.senses
    }
    assert links == [
        ("kot", "koci", "family"),
        ("kot", "pies", "antonym"),
        ("kotek", "kot", "derivation"),
        ("koci", "kot", "family"),
        ("pies", "kot", "antonym"),
        ("kocur", "kot", "synonym"),
        ("kot", "ssak", "hypernym"),
        ("kocur", "ssak", "hypernym"),
    ]


@pytest.mark.parametrize(
    ("headword", "skipped"),
    [
        ("CZASOWNIK", True),
        ("GERUNDIUM odczasownikowe", True),
        ("ZACZĄĆ_NDK", True),
        ("CZASOWNIK - PROCES NDK oznaczający zmianę", True),
        ("zrobienie _AKT_ DK", True),
        ("zmiana STAN-u", True),
        ("czasownik", False),
        ("CZASOWNIKOWY", False),
        ("typ: CZASOWNIK", False),
        ("AKTA", False),
        ("STANY Zjednoczone", False),
        ("stan", False),
    ],
)
def test_plwordnet_skips_only_names_of_classes(
    headword: str, *, skipped: bool
) -> None:
    """Capital class names are not words; other headwords are."""
    assert bool(PLWN_SKIP.search(headword)) == skipped


def test_plwordnet_entry_keys_become_columns_and_come_back() -> None:
    """The senses and their relations get columns, level by level."""
    lift = Lift.of("plwordnet", "plwordnet/lexical_entries.jsonl")
    cells = {
        "lexicon": "plwn",
        "id": "e-1",
        "written_form": "kot",
        "record": json.dumps(ENTRY),
    }
    row = Lift.of("plwordnet", "plwordnet/lexical_entries.jsonl").split_cells(
        cells
    )
    assert "lexicon" not in row
    assert not {"record", "record.tag", "record.attributes.id"} & row.keys()
    assert row["record.children.tag"] == '["Lemma","Sense","Sense"]'
    assert row["record.children.attributes.id"] == '[null,"s-1","s-3"]'
    assert row["record.children.children.tag"] == (
        '[null,["SenseRelation","Example"],null]'
    )
    assert row["record.children.children.attributes.relType"] == (
        '[null,["diminutive",null],null]'
    )
    assert row[f"record.children.children.attributes.{DC}type"] == (
        '[null,["derivation",null],null]'
    )
    assert row["record.children.children.text"] == (
        '[null,[null,"Kot śpi."],null]'
    )
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    assert names == ["id", "written_form", "record"]
    back = json.loads(row.join_cells(names, summary)["record"])
    # Neither the tag of the entry, its attributes, the whitespace, nor
    # the attributes of the lemma (already in ``written_form``) stay.
    assert back == {
        "children": [
            {"tag": "Lemma"},
            ENTRY["children"][1],
            ENTRY["children"][2],
        ]
    }


def test_plwordnet_synset_keys_become_columns_and_come_back() -> None:
    """A definition has no attributes, which is not a relation."""
    lift = Lift.of("plwordnet", "plwordnet/synsets.jsonl")
    cells = {"lexicon": "plwn", "id": "y-1", "record": json.dumps(SYNSET)}
    row = Lift.of("plwordnet", "plwordnet/synsets.jsonl").split_cells(cells)
    assert "lexicon" not in row
    assert row["record.attributes.ili"] == '"i1"'
    assert row["record.attributes.partOfSpeech"] == '"n"'
    assert row["record.children.tag"] == '["Definition","SynsetRelation"]'
    assert row["record.children.text"] == '["zwierzę. ",null]'
    assert row["record.children.attributes.relType"] == '[null,"hypernym"]'
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    back = json.loads(row.join_cells(names, summary)["record"])
    assert back == {
        "attributes": {"ili": "i1", "partOfSpeech": "n"},
        "children": SYNSET["children"],
    }
    bare = Lift.of("plwordnet", "plwordnet/synsets.jsonl").split_cells(
        {
            **cells,
            "record": json.dumps(
                {
                    "tag": "Synset",
                    "attributes": {
                        "id": "y-1",
                        "ili": "i1",
                        "partOfSpeech": "n",
                    },
                }
            ),
        }
    )
    assert bare["record.children.tag"] == ""
    back = json.loads(bare.join_cells(names, summary)["record"])
    assert "children" not in back


def test_plwordnet_tables_do_not_share_columns() -> None:
    """Each table has only the columns of its own elements."""
    entries = Lift.of("plwordnet", "x/lexical_entries.jsonl")
    synsets = Lift.of("plwordnet", "x/synsets.jsonl")
    assert entries is not synsets
    assert "record.attributes.ili" not in entries.columns_of(["record"])
    assert "record.children.children.tag" not in synsets.columns_of(["record"])


def test_wordnet_exports_entries_and_synsets_without_metadata(
    tmp_path: Path,
) -> None:
    """The lexicon description is not written as a table."""
    directory = export_wordnet_xml(
        tmp_path,
        '<LexicalEntry id="e1"><Lemma writtenForm="kot" partOfSpeech="n"/>'
        '<Sense id="u1" synset="s1"/></LexicalEntry>'
        '<Synset id="s1" partOfSpeech="n"><Definition>zwierze</Definition>'
        "</Synset>",
    )
    assert sorted(path.name for path in directory.iterdir()) == [
        "lexical_entries.jsonl",
        "sample_lexical_entries.jsonl",
        "sample_synsets.jsonl",
        "synsets.jsonl",
    ]
    entry = read_jsonl(directory / "lexical_entries.jsonl")[0]
    assert entry["written_form"] == "kot"


def test_wordnet_refuses_unknown_record_elements(tmp_path: Path) -> None:
    """Nothing but entries and synsets may be dropped silently."""
    with pytest.raises(ValueError, match="Unexpected plWordNet element"):
        export_wordnet_xml(tmp_path, '<SenseAxis id="a"/>')
