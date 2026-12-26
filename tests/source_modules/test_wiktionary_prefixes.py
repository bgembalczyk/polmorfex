"""Tests of the wiktionary_prefixes source package."""

from typing import TYPE_CHECKING

import pytest

from polmorfex.pipeline.item_deferral import (
    BrokenItem,
    ItemDeferralSpec,
    split_broken_items,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.text_cleanup import (
    TEXT_CLEANUP_SPECS,
    clean_text_row,
)
from polmorfex.readers import Entry
from tests.test_helpers import (
    load_yaml_mapping,
    read,
    write_manifest,
    write_raw_jsonl,
)

if TYPE_CHECKING:
    from pathlib import Path


def test_affix_examples_are_words_and_affixes_are_not(tmp_path: Path) -> None:
    """The listed affix only annotates its example words."""
    entries = read(
        "wiktionary_prefixes",
        tmp_path,
        "prefix\texamples\na\taspo\u0142eczny,atypowy\naktyno\t-\n",
    )
    assert entries == [
        Entry("aspo\u0142eczny", affix="a:prefix"),
        Entry("atypowy", affix="a:prefix"),
    ]


_SPEC = ItemDeferralSpec(
    key_column="prefix",
    items=(
        BrokenItem("mega", "meaning_pl", "106", "lost_exponent"),
        BrokenItem("heksa", "examples", "heksamtr", "misspelled_example"),
        BrokenItem("homo", "etymology_pl", "a; b", "merged_etymologies"),
    ),
    separators={"meaning_pl": "; ", "examples": ","},
)


@pytest.mark.parametrize(
    ("row", "kept", "deferred"),
    [
        (
            {"prefix": "mega", "meaning_pl": "pot; 106; inne"},
            {"prefix": "mega", "meaning_pl": "pot; inne"},
            ("2", "106", "lost_exponent", "meaning_pl"),
        ),
        (
            {"prefix": "heksa", "examples": "heksamtr"},
            {"prefix": "heksa", "examples": ""},
            ("1", "heksamtr", "misspelled_example", "examples"),
        ),
        (
            {"prefix": "homo", "etymology_pl": "a; b"},
            {"prefix": "homo", "etymology_pl": ""},
            ("", "a; b", "merged_etymologies", "etymology_pl"),
        ),
    ],
)
def test_split_broken_items(
    row: dict[str, str],
    kept: dict[str, str],
    deferred: tuple[str, str, str, str],
) -> None:
    """One element or a whole cell leaves; the rest stays."""
    updated, items = split_broken_items(row, _SPEC)

    assert updated == kept
    assert [item.to_cells(7) for item in items] == [("7", *deferred)]


@pytest.mark.parametrize(
    ("prefix", "column"), [("mega", "meaning_pl"), ("homo", "etymology_pl")]
)
def test_split_broken_items_requires_the_value(
    prefix: str, column: str
) -> None:
    """A listed prefix without its value stops the export."""
    with pytest.raises(ValueError, match=f"'{prefix}'.*'{column}'"):
        split_broken_items({"prefix": prefix, column: "inne"}, _SPEC)


def test_stage00b_defers_broken_items_and_keeps_them_restorable(
    tmp_path: Path,
) -> None:
    """The deferred table holds what rebuilds the original cells."""
    meaning = "fiz przedrostek układu SI oznaczający 106"
    other = "pot przedrostek wzmacniający znaczenie wyrazu"
    original = {
        "prefix": "mega",
        "meaning_pl": (
            f"{meaning}; inform przedrostek oznaczający 220; {other}"
        ),
        "examples": "megabajt",
    }
    sources = tmp_path / "sources"
    write_manifest(sources / "wiktionary_prefixes", ["prefixes.tsv"], "git")
    write_raw_jsonl(
        tmp_path / "raw",
        "wiktionary_prefixes",
        "prefixes.tsv",
        [original],
        json_columns=[],
    )
    out = tmp_path / "00b"

    SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("wiktionary_prefixes",),
        )
    )

    active = out / "wiktionary_prefixes" / "records.tsv"
    header, row = active.read_text("utf-8").splitlines()
    cells = dict(zip(header.split("\t"), row.split("\t"), strict=True))
    assert cells["meaning_pl"] == other
    table = out / "deferred" / "wiktionary_prefixes" / "records_items.tsv"
    items = [
        line.split("\t") for line in table.read_text("utf-8").splitlines()[1:]
    ]
    parts = cells["meaning_pl"].split("; ")
    for _, position, value, _, _ in items:
        parts.insert(int(position) - 1, value)
    assert "; ".join(parts) == original["meaning_pl"]
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    entry = summary["tables"]["wiktionary_prefixes"]["prefixes.tsv"][
        "records"
    ]["deferred_items"]
    assert entry["rows"] == len(items)
    assert entry["reasons"] == {"lost_exponent": len(items)}


def test_the_indent_goes_and_the_number_of_a_meaning_stays() -> None:
    """``::`` is only an indent before a meaning number."""
    spec = TEXT_CLEANUP_SPECS["wiktionary_prefixes"]
    cell = "tworzący; :: (1.1.1) oddalenia; a::b (1.1-3)"
    row, stats = clean_text_row({"meaning_pl": cell}, spec, {"meaning_pl"})
    assert row["meaning_pl"] == "tworzący; (1.1.1) oddalenia; a::b (1.1-3)"
    assert stats.indent_markers_stripped == 1
