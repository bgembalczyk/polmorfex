"""Tests of the obserwatorium_uw source package."""

import pytest

from polmorfex.pipeline.lifted_tables import (
    LIFTS,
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
