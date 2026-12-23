"""Tests of the kaikki_plwiktionary source package."""

import gzip
import json
from typing import TYPE_CHECKING

from polmorfex.readers import Entry
from tests.test_helpers import assert_staged, get_reader

if TYPE_CHECKING:
    from pathlib import Path


def test_kaikki_skips_what_is_not_a_word(tmp_path: Path) -> None:
    """Table rows, multiword forms, affixes and foreign links drop."""
    entries = [
        {
            "word": "kot",
            "pos": "noun",
            "senses": [{"tags": ["colloquial", "masculine"]}],
            "forms": [
                {"form": "kota"},
                {"form": "kotek", "tags": ["diminutive"]},
                {"form": "no-table-tags", "tags": ["table-tags"]},
                {"form": "bardziej kot"},
            ],
            "related": [{"word": "koci"}, {"word": "kot w butach"}],
            "translations": [{"word": "cat"}],
        },
        {"word": "-ek", "pos": "suffix"},
    ]
    path = tmp_path / "k.jsonl.gz"
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        handle.writelines(f"{json.dumps(entry)}\n" for entry in entries)
    reader = get_reader("kaikki_plwiktionary")
    assert assert_staged(reader((path,)), tmp_path) == [
        Entry(
            "kot",
            "kot",
            "N",
            qualifiers="pot.",
            links=(("kot", "koci", "family"),),
        ),
        Entry("kota", "kot", "N"),
        Entry("kotek", "kot", "N", qualifiers="zdrobn."),
        Entry("koci"),
    ]
