"""Tests of the obserwatorium_uw source package."""

import json

import pytest

from polmorfex.pipeline.lifted_tables import (
    LIFTS,
    lifted_columns,
    original_columns,
)
from tests.test_helpers import uw_cells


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
