"""Tests of the unisegments_metamorphosis source package."""

import json

import pytest

from polmorfex.pipeline.lifted_tables import (
    LIFTS,
    join_cells,
    lifted_columns,
    original_columns,
)
from tests.test_helpers import unisegments_cells


def test_unisegments_annotation_keys_become_columns_and_come_back() -> None:
    """The keys of the annotation and its features get columns."""
    lift = LIFTS["unisegments_metamorphosis"]
    cells = unisegments_cells("Case=Nom|Number=Sing")
    row = lift.split_cells(cells)
    assert not {"annotation_json.PPM", "annotation_json.annot_name"} & {*row}
    assert row["annotation_json.UD_feats.Case"] == '["Nom"]'
    assert row["annotation_json.UD_feats.Number"] == '["Sing"]'
    assert row["annotation_json.UD_feats.Gender"] == "[null]"
    assert json.loads(row["annotation_json.segmentation.span"]) == [[0, 1]]
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    assert names == ["form", "annotation_json", "dataset"]
    back = join_cells(row, names, summary)
    # The dropped PPM and annot_name do not come back.
    assert json.loads(back["annotation_json"].replace('\\"', '"')) == {
        "UD_feats": "Case=Nom|Number=Sing",
        "segmentation": [{"span": [0, 1]}],
    }
    empty = lift.split_cells(cells | {"annotation_json": "{}"})
    assert join_cells(empty, names, summary)["annotation_json"] == "{}"
    with pytest.raises(ValueError, match="outside the columns"):
        lift.split_cells(cells | {"annotation_json": "not json"})


def test_unisegments_features_of_several_tokens_come_back() -> None:
    """Groups of features, also empty ones, keep their order."""
    lift = LIFTS["unisegments_metamorphosis"]
    summary = lift.describe(["form", "annotation_json", "dataset"])
    names = ["form", "annotation_json", "dataset"]
    for feats in (
        "",
        "Aspect=Imp|Number=Sing||Number=Plur",
        "Aspect=Imp||||Clitic=Yes|Number=Sing",
    ):
        row = lift.split_cells(unisegments_cells(feats))
        back = join_cells(row, names, summary)["annotation_json"]
        assert json.loads(back.replace('\\"', '"'))["UD_feats"] == feats
    row = lift.split_cells(unisegments_cells("Aspect=Imp||Number=Plur"))
    assert row["annotation_json.UD_feats.Aspect"] == '["Imp",null]'
    assert row["annotation_json.UD_feats.Number"] == '[null,"Plur"]'


def test_unisegments_features_that_cannot_come_back_are_refused() -> None:
    """Unknown, repeated or unordered features are refused."""
    lift = LIFTS["unisegments_metamorphosis"]
    for feats in (
        "Unknown=1",
        "Case=Nom|Case=Gen",
        "Number=Sing|Case=Nom",
        "Case",
        "Case=",
        "Case=Nom|||Number=Sing",
    ):
        with pytest.raises(ValueError, match="outside the columns"):
            lift.split_cells(unisegments_cells(feats))
