"""Tests of the plwordnet source package."""

from typing import TYPE_CHECKING

import pytest

from tests.test_helpers import export_wordnet_xml, read_jsonl

if TYPE_CHECKING:
    from pathlib import Path

import json
from typing import TYPE_CHECKING

from polmorfex.pipeline.lifted_tables import (
    Lift,
    lifted_columns,
    original_columns,
)
from tests.test_helpers import (
    DC,
    ENTRY,
    SYNSET,
)

if TYPE_CHECKING:
    from pathlib import Path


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
