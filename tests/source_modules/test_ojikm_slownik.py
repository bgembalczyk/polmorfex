"""Tests of the ojikm_slownik source package."""

from typing import TYPE_CHECKING

from polmorfex.readers import Entry
from polmorfex.source_modules.ojikm_slownik.fetcher import parse_ojikm_post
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


def test_post_of_the_dictionary_is_parsed() -> None:
    """The fetcher takes the fields from the HTML of a post."""
    post = {
        "id": 62,
        "title": {"rendered": "banan"},
        "date": "2021-05-25T14:08:52",
        "link": "https://example.org/slownik/banan/",
        "content": {
            "rendered": (
                "<p>Definicja.</p>"
                "<p><strong>Przykład użycia</strong></p>"
                "<p><em>Ale banan!</em></p>"
            )
        },
    }
    parsed_post = parse_ojikm_post(post)
    assert parsed_post["headword"] == "banan"
    assert parsed_post["definition"] == "Definicja."
    assert parsed_post["examples"] == "Ale banan!"
