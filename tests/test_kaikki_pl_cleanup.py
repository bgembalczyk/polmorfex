"""Tests of the Kaikki PL cleanup rules of Stage 00b."""

import json

import pytest

from polmorfex.pipeline.form_cleanup import (
    FormsSenseIndexRule,
    extract_forms_sense_index_exception,
)
from polmorfex.pipeline.pl_cleanup import (
    join_link_target,
    split_link_target,
    split_malformed_forms,
    split_malformed_gloss,
    split_pl_links,
)
from polmorfex.pipeline.related_cleanup import related_defer_reason


def _cell(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _forms_row(
    word: str, forms: list[str], senses: list[str] | None = None
) -> dict[str, str]:
    return {
        "word": _cell(word),
        "senses.sense_index": _cell("1.1"),
        "forms.form": _cell(forms),
        "forms.sense_index": _cell(senses or ["1.1"] * len(forms)),
    }


@pytest.mark.parametrize(
    "form",
    [
        "patrzcie / patrzajcie się",
        "rzad. wycieczesz",
        "reżyserzy, reżyserowie",
        "(tylko po „ku”) Chorzowu Staremu",
        "+ Ani",
        "nie",
    ],
)
def test_malformed_form_is_deferred(form: str) -> None:
    """A visibly broken form leaves the record alone."""
    updated, deferred = split_malformed_forms(_forms_row("x", [form, "xa"]))
    assert [item.reason for item in deferred] == ["malformed_form"]
    assert json.loads(updated["forms.form"]) == ["xa"]
    assert json.loads(updated["forms.sense_index"]) == ["1.1"]


@pytest.mark.parametrize(
    ("word", "form"),
    [
        ("km/h", "km/h"),
        ("czadzie", "cza\u00addzie"),
        ("mzw", "mzw"),
    ],
)
def test_form_like_its_headword_is_kept(word: str, form: str) -> None:
    """Characters of the headword and soft hyphens are not errors."""
    assert split_malformed_forms(_forms_row(word, [form]))[1] == []


def test_form_of_other_sense_is_deferred() -> None:
    """Forms of another sense leave, covering ranges stay."""
    row = _forms_row("zbójnicki", ["a", "b"], ["1.1", "1.2"])
    updated, deferred = split_malformed_forms(row)
    assert [item.reason for item in deferred] == ["form_of_other_sense"]
    assert json.loads(updated["forms.form"]) == ["a"]
    both = _forms_row("żołądź", ["a", "b"], ["1.1, 2.1", "1.1, 3.1"])
    assert split_malformed_forms(both)[1] == []


@pytest.mark.parametrize(
    ("gloss", "deferred"),
    [("ptak;", True), ("ptak^(1)", True), ("ptak (mały)", False)],
)
def test_malformed_gloss(gloss: str, *, deferred: bool) -> None:
    """A truncated or cited gloss leaves the cell empty."""
    updated, items = split_malformed_gloss({"senses.glosses": _cell(gloss)})
    assert bool(items) is deferred
    assert updated["senses.glosses"] == ("" if deferred else _cell(gloss))


@pytest.mark.parametrize(
    ("word", "reason"),
    [
        ("kto…", "ellipsis"),
        ("...", "ellipsis"),
        ("(1 kot", "truncated"),
        ("kot,", "truncated"),
        ("kot +", "truncated"),
        ("zob. kot", "cross_reference"),
        ("kot^(2)", "citation"),
        ("500+", ""),
        ("LGBT+", ""),
    ],
)
def test_related_defer_reason(word: str, reason: str) -> None:
    """Broken related words are told apart from correct ones."""
    assert related_defer_reason(word) == reason


def test_link_without_language_is_deferred() -> None:
    """Only links whose target names an anchor stay."""
    good = ["Dogge", "Dogge#Dogge (język niemiecki)"]
    cell, items = split_pl_links(
        _cell([["niem.", "Słownik języka niemieckiego"], good])
    )
    assert json.loads(cell) == [good]
    assert [item.reason for item in items] == ["link_without_language"]


@pytest.mark.parametrize(
    ("value", "matched"),
    [
        ("1", True),
        ("1-2", True),
        ("1.1, 2.1", True),
        ("1.1-", True),
        (["1.1, 2.1", "1.1, 3.1"], True),
        ("2", False),
        ("1.2", False),
        ("?", False),
    ],
)
def test_covering_sense_range_is_no_exception(
    value: object, *, matched: bool
) -> None:
    """Only ranges missing the row sense stay as exceptions."""
    row = {
        "forms.form": _cell(["a", "b"]),
        "forms.sense_index": _cell(value),
        "senses.sense_index": _cell("1.1"),
    }
    exc, found = extract_forms_sense_index_exception(
        row, FormsSenseIndexRule()
    )
    assert found is matched
    assert (exc is None) is matched


@pytest.mark.parametrize(
    ("target", "page", "lang"),
    [
        ("kot#kot (język polski)", "kot", ""),
        ("Dogge#Dogge (język niemiecki)", "Dogge", "język niemiecki"),
        (
            "hytte#hytte (język norweski (bokmål))",
            "hytte",
            "język norweski (bokmål)",
        ),
        ("canis#la", "canis", "#la"),
        ("Buddha# Buddha", "Buddha", "# Buddha"),
    ],
)
def test_link_target_round_trip(target: str, page: str, lang: str) -> None:
    """Every anchor is split and rebuilt without repairs."""
    assert split_link_target(target) == (page, lang)
    assert join_link_target(page, lang) == target
