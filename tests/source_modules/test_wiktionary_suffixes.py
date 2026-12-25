"""Tests of the wiktionary_suffixes source package."""

from typing import TYPE_CHECKING

import pytest

from polmorfex.pipeline.item_deferral import split_broken_items
from polmorfex.pipeline.text_cleanup import (
    TEXT_CLEANUP_SPECS,
    clean_text_row,
)
from polmorfex.readers import Entry
from polmorfex.source_modules.wiktionary_suffixes.broken_items import (
    BROKEN_ITEMS,
)
from tests.test_helpers import read

if TYPE_CHECKING:
    from pathlib import Path


def test_suffix_examples_name_their_suffix(tmp_path: Path) -> None:
    """Rows without examples give nothing."""
    entries = read(
        "wiktionary_suffixes",
        tmp_path,
        "suffix\tkind\texamples\nka\tsuffix\tkotka\nach\tsuffix_form\t-\n",
    )
    assert entries == [Entry("kotka", affix="ka:suffix")]


def test_correction_replaces_only_the_expected_cell() -> None:
    """A listed cell is fixed; another old value stops the export."""
    spec = TEXT_CLEANUP_SPECS["wiktionary_suffixes"]
    cols = {"suffix", "meaning_en"}
    row, stats = clean_text_row(
        {"suffix": "iec", "meaning_en": ""}, spec, cols
    )
    assert row["meaning_en"] == "alternative form of -ec"
    assert stats.corrections_applied == 1
    with pytest.raises(ValueError, match="'iec' expects '', got 'new'"):
        clean_text_row({"suffix": "iec", "meaning_en": "new"}, spec, cols)


@pytest.mark.parametrize(
    ("cell", "cleaned", "counts"),
    [
        ("…tworzy", "tworzy", (1, 0)),
        ("tworzy; … nazwy; …formy", "tworzy; nazwy; formy", (0, 2)),
        ("nazwy od… i dalej", "nazwy od… i dalej", (0, 0)),
    ],
)
def test_ellipsis_is_removed_only_before_a_meaning(
    cell: str, cleaned: str, counts: tuple[int, int]
) -> None:
    """An ellipsis after a word belongs to the text."""
    spec = TEXT_CLEANUP_SPECS["wiktionary_suffixes"]
    row, stats = clean_text_row({"meaning_pl": cell}, spec, {"meaning_pl"})
    assert row["meaning_pl"] == cleaned
    assert (
        stats.leading_ellipsis_stripped,
        stats.inner_ellipsis_stripped,
    ) == counts


def test_broken_values_are_deferred_whole_or_one_element() -> None:
    """Only the listed value of the listed suffix leaves the row."""
    meaning = "tworzący rzeczowniki rodzaju żeńskiego"
    row, items = split_broken_items(
        {
            "suffix": "yna",
            "etymology_pl": "zob -ina",
            "meaning_pl": f"{meaning}; zob -ina#pl -ina",
        },
        BROKEN_ITEMS,
    )
    assert (row["meaning_pl"], row["etymology_pl"]) == (meaning, "")
    assert [(i.column, i.item, i.reason) for i in items] == [
        ("etymology_pl", "", "cross_reference"),
        ("meaning_pl", "2", "cross_reference"),
    ]
    row, items = split_broken_items(
        {"suffix": "ż", "examples": "któż,pomoże,czemuż"}, BROKEN_ITEMS
    )
    assert row["examples"] == "któż,czemuż"
    similar = {"suffix": "ina", "etymology_pl": "zob -ina"}
    assert split_broken_items(similar, BROKEN_ITEMS) == (similar, [])
