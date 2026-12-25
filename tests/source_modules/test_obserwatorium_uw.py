"""Tests of the obserwatorium_uw source package."""

import json
from typing import TYPE_CHECKING

import pytest

from polmorfex.pipeline.lifted_tables import (
    LIFTS,
    lifted_columns,
    original_columns,
)
from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.readers import Entry, json_values
from polmorfex.readers.base.entry import Analysis, Feature
from polmorfex.source_modules.obserwatorium_uw.adapter import uw
from polmorfex.source_modules.obserwatorium_uw.functions import uw_entries
from tests.test_helpers import read, uw_cells

if TYPE_CHECKING:
    from pathlib import Path


def test_uw_takes_the_origin_from_tags(tmp_path: Path) -> None:
    """Single-word entries retain their origin in the word list view."""
    entries = read(
        "obserwatorium_uw",
        tmp_path,
        '{"headword": "preper", "tags": [{"label": "Pochodzenie angielskie"}'
        ', {"label": "Derywat prosty"}], "senses": [{"fields": '
        '[{"label": "Definicja", "text": "d"}]}]}\n'
        '{"headword": "nowy rok, nowy ja", "tags": []}\n',
    )
    assert entries == [
        Entry("preper", "preper", qualifiers="neol.", origin="en")
    ]


def test_uw_links_cross_references_and_variants(tmp_path: Path) -> None:
    """Fields of the entry and of its senses name other words.

    Stage 00b lists the targets and the variants of a link field.
    """
    path = tmp_path / "entries.jsonl"
    path.write_text(
        '{"headword": "netoholizm", "tags": [{"label": "Jednostka ciągła"}],'
        ' "fields": [{"label": "Odsyłacze", "text":'
        ' [{"target": "netoholik", "target_homonym": ""},'
        ' {"target": "netoholiczka", "target_homonym": ""}]}], "senses":'
        ' [{"fields": [{"label": "Warianty", "text":'
        ' [{"variant": "net-oholizm"}]}]}]}\n',
        encoding="utf-8",
    )
    entries = [entry for row in json_values(path) for entry in uw_entries(row)]
    (entry,) = entries
    assert (entry.form, entry.qualifiers) == ("netoholizm", "neol.")
    assert entry.links == (
        ("netoholizm", "netoholik", "see_also"),
        ("netoholizm", "netoholiczka", "see_also"),
        ("netoholizm", "net-oholizm", "variant"),
    )


def test_uw_phrase_entries() -> None:
    """Phrase headwords retain lexical information without word keys."""
    phrases = ("hip hopolo", "weganizować się", "elektroniczna taca")
    rows = [
        {"word": phrase, "tags": "[]", "senses": "[]"} for phrase in phrases
    ]
    entries = [entry for row in rows for entry in uw(Row(row))]
    assert len(entries) == len(phrases)
    for entry, phrase in zip(entries, phrases, strict=True):
        assert entry.form == entry.lemma == ""
        assert entry.analyses == (Analysis(form=phrase),)
        assert not entry.senses


def test_uw_phrase_rich_fields(tmp_path: Path) -> None:
    """Derivational notes and sense links survive normalization."""
    (entry,) = uw(
        Row(
            {
                "word": "weganizować się",
                "tags": json.dumps([{"label": "Derywat prosty"}]),
                "fields": json.dumps(
                    [
                        {
                            "label": "Informacja słowotwórcza",
                            "text": "od weganizm",
                        },
                        {
                            "label": "Informacja o pochodzeniu jednostki",
                            "text": "polski",
                        },
                    ]
                ),
                "senses": json.dumps(
                    [
                        {
                            "fields": [
                                {
                                    "label": "Definicja",
                                    "text": "przechodzić na weganizm",
                                },
                                {
                                    "label": "Odsyłacze",
                                    "text": [
                                        {
                                            "target": "weganizm",
                                            "target_homonym": "",
                                        }
                                    ],
                                },
                                {
                                    "label": "Warianty",
                                    "text": [{"variant": "weganizować"}],
                                },
                            ]
                        }
                    ]
                ),
            }
        )
    )
    assert entry.fields == (Feature("Informacja słowotwórcza", "od weganizm"),)
    assert entry.labels == ("Derywat prosty",)
    etymology = entry.etymology
    assert etymology is not None
    assert etymology.text == "polski"
    assert entry.senses[0].glosses == ("przechodzić na weganizm",)
    assert [(r.word, r.other, r.relation) for r in entry.relations] == [
        ("weganizować się", "weganizm", "see_also"),
        ("weganizować się", "weganizować", "variant"),
    ]


def test_observatory_fields_get_columns_by_label() -> None:
    """The text and html of each label are columns of their own."""
    lift = LIFTS["obserwatorium_uw"]
    fields = (
        '[{"label":"Wymowa","text":"t","html":"<p>t</p>"},'
        '{"label":"Hasło opublikowane","text":"d","html":"<p>d</p>"}]'
    )
    cells = uw_cells(fields)
    row = lift.split_cells(cells)
    # The texts of some labels are accepted, but not kept.
    assert "fields.Wymowa.text" not in row
    assert row["fields.Wymowa.html"] == '"<p>t</p>"'
    assert "fields.Hasło opublikowane.text" not in row
    assert "fields.Hasło opublikowane.html" not in row
    assert row["fields.Odsyłacze.text"] == ""
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    assert names == ["fields", "headword", "senses", "tags", "dataset"]
    back = json.loads(row.join_cells(names, summary)["fields"])
    # The order of the labels is the one of the columns.
    assert back == [{"label": "Wymowa", "html": "<p>t</p>"}]
    empty = lift.split_cells(uw_cells(""))
    assert empty.join_cells(names, summary)["fields"] == ""


def test_observatory_fields_that_cannot_come_back_are_refused() -> None:
    """A repeated or unknown label, or an unknown key, is refused."""
    lift = LIFTS["obserwatorium_uw"]
    for fields in (
        '[{"label":"Wymowa","text":"a"},{"label":"Wymowa","text":"b"}]',
        '[{"label":"Nieznana","text":"a"}]',
        '[{"label":"Wymowa","text":"a","extra":1}]',
        '[{"label":"Wymowa"}]',
        '[{"label":"Wymowa","text":null}]',
        "[]",
    ):
        with pytest.raises(ValueError, match="outside the columns"):
            lift.split_cells(uw_cells(fields))
