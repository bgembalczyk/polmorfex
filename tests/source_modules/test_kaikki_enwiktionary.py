"""Tests of the kaikki_enwiktionary source package."""

import json
from typing import TYPE_CHECKING

import pytest

from polmorfex.pipeline.lifted_tables import (
    LIFTS,
    Lift,
    join_cells,
    lifted_columns,
    original_columns,
)
from polmorfex.pipeline.word_extraction import read_raw_records
from tests.test_helpers import kaikki_cells

if TYPE_CHECKING:
    from pathlib import Path

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


def test_jsonl_records_preserve_null_and_missing_cells(tmp_path: Path) -> None:
    """Restore empty cells for missing keys and retain JSON nulls."""
    path = tmp_path / "records.jsonl"
    path.write_text(
        '{"word":null,"dataset":"kaikki_enwiktionary"}\n', encoding="utf-8"
    )
    row = next(
        read_raw_records(
            path,
            "dump.jsonl",
            "records",
            {
                "columns": ["word", "pos", "dataset"],
                "json_columns": ["word", "pos"],
            },
        )
    )
    assert row.cells == {
        "word": "null",
        "pos": "",
        "dataset": "kaikki_enwiktionary",
    }


def test_kaikki_keys_become_columns_of_values() -> None:
    """Each key of a list of objects gets a column of its values."""
    cells = kaikki_cells()
    columns = LIFTS["kaikki_enwiktionary"].columns_of(list(cells))
    assert "lang" not in columns
    assert "wikipedia" not in columns
    assert columns[:3] == ["forms.form", "forms.source", "forms.tags"]
    row = Lift.of("kaikki_enwiktionary").split_cells(cells)
    assert list(row) == columns
    assert json.loads(row["forms.form"]) == ["kota", "kot"]
    assert json.loads(row["forms.source"]) == ["declension", None]
    assert json.loads(row["forms.tags"]) == [["genitive"], None]
    assert "senses.glosses" not in row
    assert row["senses.tags"] == ""
    assert "sounds.ipa" not in row
    assert row["word"] == '"kot"'


def test_kaikki_columns_join_back_to_the_lists_of_objects() -> None:
    """The records come back, except for the order of their keys."""
    lift = LIFTS["kaikki_enwiktionary"]
    cells = kaikki_cells()
    row = lift.split_cells(cells)
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    assert names == ["forms", "senses", "word", "dataset"]
    back = join_cells(row, names, summary)
    assert json.loads(back["forms"]) == json.loads(cells["forms"])
    assert back["senses"] == ""
    assert back["word"] == cells["word"]


def test_object_with_an_unknown_key_or_null_is_refused() -> None:
    """A key without a column, or a null, would not come back."""
    for forms in ('[{"form":"a","unknown":1}]', '[{"form":null}]'):
        cells = kaikki_cells() | {"forms": forms}
        with pytest.raises(ValueError, match="outside the columns"):
            Lift.of("kaikki_enwiktionary").split_cells(cells)


def test_kaikki_keys_stage_00c_does_not_read_are_not_kept() -> None:
    """Skipped keys are accepted, and dropped lists are not read."""
    lift = LIFTS["kaikki_enwiktionary"]
    cells = kaikki_cells() | {
        "synonyms": '[{"word":"kotek","source":"x","english":"cat"}]',
        "derived": '[{"word":"kotka","sense":"x","english":"cat"}]',
        "meronyms": '[{"word":"łapa"}]',
        "sounds": '[{"ipa":"/kɔt/"}]',
        "related": '[{"word":"kotek","sense":"x","roman":"y"}]',
    }
    columns = lift.columns_of(list(cells))
    assert not any(name.startswith("synonyms") for name in columns)
    assert "derived.word" in columns
    # The sense of a related word is read, to tell which sense it is of.
    assert "derived.sense" in columns
    assert "related.sense" in columns
    assert "derived.english" not in columns
    assert "related.word" in columns
    assert not any(name.startswith(("meronyms", "sounds")) for name in columns)
    row = lift.split_cells(cells)
    assert json.loads(row["derived.word"]) == ["kotka"]
    assert json.loads(row["derived.sense"]) == ["x"]
    assert json.loads(row["related.word"]) == ["kotek"]
    assert list(row) == columns
    unknown = cells | {"derived": '[{"word":"a","unknown":1}]'}
    with pytest.raises(ValueError, match="outside the columns"):
        lift.split_cells(unknown)
