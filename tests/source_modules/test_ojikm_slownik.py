"""Tests of the ojikm_slownik source package."""

from typing import TYPE_CHECKING

from polmorfex.readers import Entry
from tests.test_helpers import read

if TYPE_CHECKING:
    from pathlib import Path


def test_slang_headwords_split_into_spellings(tmp_path: Path) -> None:
    """Definitions, suffixes and phrases are not words."""
    entries = read(
        "ojikm_slownik",
        tmp_path,
        '{\n "headword": "bejtowa\\u0107/ bejt",\n "definition": "x y"\n}\n'
        '{"headword": "-ara"}\n{"headword": "w/e"}\n'
        '{"headword": "da\\u0107 (komu\\u015b) kolna\\u0105\\u0107"}\n',
    )
    assert entries == [
        Entry(word, word, qualifiers="slang")
        for word in ("bejtowa\u0107", "bejt")
    ]
