"""Tests of the plwordnet source package."""

from typing import TYPE_CHECKING

import pytest

from tests.helpers import export_wordnet_xml, read_jsonl

if TYPE_CHECKING:
    from pathlib import Path

import json
from typing import TYPE_CHECKING

from polmorfex.pipeline.lifted_tables import (
    Lift,
    lifted_columns,
    original_columns,
)
from polmorfex.source_modules.plwordnet.constants import PLWN_SKIP
from tests.helpers import (
    DC,
    ENTRY,
    SYNSET,
)

if TYPE_CHECKING:
    from pathlib import Path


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


def test_plwordnet_synset_keys_become_columns_and_come_back() -> None:
    """A definition has no attributes, which is not a relation."""
    cells = {"lexicon": "plwn", "id": "y-1", "record": json.dumps(SYNSET)}
    row = Lift.of("plwordnet", "plwordnet/synsets.jsonl").split_cells(cells)
    assert "lexicon" not in row
    assert row["record.attributes.ili"] == '"i1"'
    assert row["record.attributes.partOfSpeech"] == '"n"'
    assert row["record.children.tag"] == '["Definition","SynsetRelation"]'
    assert row["record.children.text"] == '["zwierzę. ",null]'
    assert row["record.children.attributes.relType"] == '[null,"hypernym"]'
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
