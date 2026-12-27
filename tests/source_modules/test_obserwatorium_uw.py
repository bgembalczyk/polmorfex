"""Tests of the obserwatorium_uw source package."""

import json

import pytest

from polmorfex.pipeline.lifted_tables import (
    LIFTS,
    lifted_columns,
    original_columns,
)
from polmorfex.pipeline.source_words.table_writers.column_layout import (
    COLUMN_LAYOUTS,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.column_layout import (
    UwColumnLayout,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.records import (
    uw_columns,
)
from tests.helpers import uw_cells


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


def test_uw_column_layout_is_registered() -> None:
    """The UW source registers its own column layout."""
    assert COLUMN_LAYOUTS["obserwatorium_uw"] is UwColumnLayout


def test_uw_column_layout_cleans_columns() -> None:
    """The UW layout cleans columns the way uw_columns does."""
    layout = UwColumnLayout(
        active_columns=["headword", "fields.Wymowa.html", "tags.label"],
        sparse=(),
        constants={},
        derived_head_rules={},
        companions=(),
        dictionary_specs=(),
        splits={},
        source="obserwatorium_uw",
        clean_etymology=False,
        clean_pl_etymology=False,
        clean_related=False,
        forms_source_rule=None,
        forms_sense_index_rule=None,
    )
    columns = ["headword", "fields.Wymowa.html", "tags.label"]
    assert layout.cleaned_columns("records", columns) == uw_columns(
        "records", columns
    )
