"""Tests of the unisegments_metamorphosis source package."""

import json
from typing import TYPE_CHECKING

import pytest

from polmorfex.pipeline.lifted_tables import (
    LIFTS,
    lifted_columns,
    original_columns,
)
from polmorfex.pipeline.singleton_lists import unwrap_row
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.pipeline.unisegments_cleanup import (
    COMPACT_COLUMNS,
    INCONSISTENT_ANIMACY_REASON,
    SEGMENTATION_MISMATCH_REASON,
    UNRESTORABLE_FEATURES_REASON,
    compact_row,
    restore_row,
    unisegments_deferral_hit,
)
from polmorfex.source_modules.unisegments_metamorphosis.adapter import (
    unisegments,
)
from tests.test_helpers import (
    load_yaml_mapping,
    unisegments_cells,
    write_raw_jsonl,
)
from tests.test_helpers import singleton_lists_write_manifest as write_manifest

if TYPE_CHECKING:
    from pathlib import Path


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
    back = row.join_cells(names, summary)
    # The dropped PPM and annot_name do not come back.
    assert json.loads(back["annotation_json"].replace('\\"', '"')) == {
        "UD_feats": "Case=Nom|Number=Sing",
        "segmentation": [{"span": [0, 1]}],
    }
    empty = lift.split_cells(cells | {"annotation_json": "{}"})
    assert empty.join_cells(names, summary)["annotation_json"] == "{}"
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
        back = row.join_cells(names, summary)["annotation_json"]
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


def _row(
    form: str, feats: str, segmentation: str | None = None
) -> dict[str, str]:
    """Return one unwrapped lifted row, as Stage 00b checks it."""
    segmentation = segmentation or form
    spans, start = [], 0
    for morph in segmentation.split(" + "):
        spans.append({"span": list(range(start, start + len(morph)))})
        start += len(morph)
    cells = {
        "form": form,
        "lemma": form,
        "upos": "X",
        "segmentation": segmentation,
        "annotation_json": json.dumps(
            {"UD_feats": feats, "segmentation": spans}
        ).replace('"', '\\"'),
    }
    lifted = LIFTS["unisegments_metamorphosis"].split_cells(cells)
    columns = tuple(
        name for name in lifted if name.startswith("annotation_json.UD_")
    )
    row, multi = unwrap_row(lifted, columns, {})
    assert not multi
    return row


def _round_trip(row: dict[str, str]) -> dict[str, str]:
    """Check that ``row`` comes back and return its table cells."""
    assert unisegments_deferral_hit(row, tuple(row)) == ("", ())
    cells = compact_row(row)
    assert tuple(cells) == COMPACT_COLUMNS
    assert restore_row(cells, tuple(row)) == row
    return cells


@pytest.mark.parametrize(
    ("form", "feats"),
    [
        ("kto", "Case=Nom"),
        (
            "robię",
            (
                "Aspect=Imp|Mood=Ind|Number=Sing|Person=1|Tense=Pres"
                "|VerbForm=Fin|Voice=Act"
            ),
        ),
        (
            "zrobię",
            (
                "Aspect=Perf|Mood=Ind|Number=Sing|Person=1|Tense=Fut"
                "|VerbForm=Fin|Voice=Act"
            ),
        ),
        (
            "robił",
            (
                "Animacy=Hum|Aspect=Imp|Gender=Masc|Mood=Ind|Number=Sing"
                "|Tense=Past|VerbForm=Fin|Voice=Act"
            ),
        ),
        ("robiąc", "Aspect=Imp|Tense=Pres|VerbForm=Conv|Voice=Act"),
        ("robić", "Aspect=Imp|VerbForm=Inf|Voice=Act"),
    ],
)
def test_unisegments_verb_features_are_derived(form: str, feats: str) -> None:
    """Every row of the verb rules is dropped and restored."""
    assert _round_trip(_row(form, feats))["other_feats"] == ""


@pytest.mark.parametrize(
    ("feats", "gender"),
    [
        ("Animacy=Hum|Gender=Masc", "Masc.Hum"),
        ("Animacy=Inan|Gender=Masc", "Masc.Inan"),
        ("Gender=Fem", "Fem"),
        ("Gender=Neut", "Neut"),
        ("Case=Nom", ""),
        ("", ""),
    ],
)
def test_unisegments_gender_joins_animacy(feats: str, gender: str) -> None:
    """``Animacy`` is part of the ``gender`` cell."""
    cells = _round_trip(_row("kota", feats, "kot + a"))
    assert cells["gender"] == gender
    assert cells["other_feats"] == ""


@pytest.mark.parametrize(
    ("form", "feats"),
    [
        ("jako", "ConjType=Pred"),
        ("nim", "PrepCase=Pre|Variant=Long"),
        ("widać", "Mood=Ind|Tense=Pres|VerbForm=Fin|VerbType=Quasi"),
    ],
)
def test_unisegments_other_features_are_kept(form: str, feats: str) -> None:
    """Features without a column or a rule stay in ``other_feats``."""
    assert _round_trip(_row(form, feats))["other_feats"] == feats


def test_unisegments_other_features_override_the_rules() -> None:
    """A value unlike the predicted one is stored and wins."""
    feats = "Aspect=Imp|VerbForm=Inf|Voice=Pass"
    cells = _round_trip(_row("robić", feats))
    assert cells["other_feats"] == "Voice=Pass"


@pytest.mark.parametrize(
    ("row", "reason", "column"),
    [
        (
            _row("robić", "Aspect=Imp|VerbForm=Inf"),
            UNRESTORABLE_FEATURES_REASON,
            "annotation_json.UD_feats.Voice",
        ),
        (
            _row("kot", "Gender=Masc"),
            INCONSISTENT_ANIMACY_REASON,
            "annotation_json.UD_feats.Animacy",
        ),
        (
            _row("kot", "Animacy=Hum|Gender=Fem"),
            INCONSISTENT_ANIMACY_REASON,
            "annotation_json.UD_feats.Animacy",
        ),
        (
            _row("kota", "Case=Gen", "kot + a")
            | {"annotation_json.segmentation.span": "[[0,1],[2,3]]"},
            SEGMENTATION_MISMATCH_REASON,
            "annotation_json.segmentation.span",
        ),
        (
            _row("kota", "Case=Gen") | {"segmentation": "kot + y"},
            SEGMENTATION_MISMATCH_REASON,
            "segmentation",
        ),
    ],
)
def test_unisegments_unrestorable_rows_are_refused(
    row: dict[str, str], reason: str, column: str
) -> None:
    """A row which would not come back is deferred with a reason."""
    hit_reason, columns = unisegments_deferral_hit(row, tuple(row))
    assert hit_reason == reason
    assert column in columns


def test_unisegments_stage00a_to_00b_round_trip(tmp_path: Path) -> None:
    """Records written by Stage 00b read back as they were."""
    source = "unisegments_metamorphosis"
    write_manifest(tmp_path / "sources", source)
    records = [
        {
            "form": form,
            "lemma": form,
            "upos": "VERB",
            "segmentation": segmentation,
            "annotation_json": json.dumps(
                {"UD_feats": feats, "segmentation": spans}
            ),
            "dataset": source,
        }
        for form, segmentation, feats, spans in (
            # Without ``Voice`` the rules would add one: deferred. A
            # deferred first row also creates the active table.
            (
                "być",
                "być",
                "Aspect=Imp|VerbForm=Inf",
                [{"span": [0, 1, 2]}],
            ),
            (
                "robić",
                "rob + ić",
                "Aspect=Imp|VerbForm=Inf|Voice=Act",
                [{"span": [0, 1, 2]}, {"span": [3, 4]}],
            ),
        )
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        source,
        "pol-Metamorphosis.useg",
        records,
        json_columns=[],
    )
    out = tmp_path / "00b"
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=tmp_path / "sources",
            output_dir=out,
            sources=(source,),
        )
    )
    assert (result.records, result.deferred) == (1, 1)
    tables = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))[
        "tables"
    ][source]
    (record,) = RawSource(out, source, tables).records("records")
    assert list(record.cells) == [
        "form",
        "lemma",
        "upos",
        "segmentation",
        "annotation_json",
        "dataset",
    ]
    got = json.loads(record.cells["annotation_json"].replace('\\"', '"'))
    assert got == json.loads(records[1]["annotation_json"])
    assert record.cells["dataset"] == source


def test_wrong_annotations_are_deferred(tmp_path: Path) -> None:
    """A wrong value is left out of the table and of Stage 00c."""
    source = "unisegments_metamorphosis"
    write_manifest(tmp_path / "sources", source)
    records = [
        {
            "form": form,
            "lemma": form,
            "upos": upos,
            "segmentation": form,
            "annotation_json": json.dumps(
                {
                    "UD_feats": feats,
                    "segmentation": [{"span": list(range(len(form)))}],
                }
            ),
            "dataset": source,
        }
        for form, upos, feats in (
            ("wami", "PRON", "Number=Plur|Person=1"),
            ("nami", "PRON", "Number=Plur|Person=1"),
            ("byle", "AUX", ""),
        )
    ]
    write_raw_jsonl(
        tmp_path / "raw",
        source,
        "pol-Metamorphosis.useg",
        records,
        json_columns=[],
    )
    out = tmp_path / "00b"
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=tmp_path / "sources",
            output_dir=out,
            sources=(source,),
        )
    )
    assert (result.records, result.deferred) == (len(records), 0)
    tables = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))[
        "tables"
    ][source]
    entry = tables["pol-Metamorphosis.useg"]["records"]
    assert entry["deferred_items"]["reasons"] == {"wrong_annotation": 2}
    back = list(RawSource(out, source, tables).records("records"))
    assert [r.cells["upos"] for r in back] == ["PRON", "PRON", ""]
    analyses = [
        analysis
        for record in back
        for entry in unisegments(record.cells)
        for analysis in entry.analyses
    ]
    assert [a.pos for a in analyses] == ["PRON", "PRON", ""]
    assert ["Person" in {f.name for f in a.features} for a in analyses] == [
        False,
        True,
        False,
    ]
