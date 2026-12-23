"""Tests of the ojikm_korpus source package."""

from typing import TYPE_CHECKING

from polmorfex.readers import Entry
from polmorfex.source_modules.ojikm_korpus.fetcher import (
    parse_ojikm_korpus_html,
)
from polmorfex.source_modules.ojikm_slownik.fetcher import parse_ojikm_post
from tests.test_helpers import read

if TYPE_CHECKING:
    from pathlib import Path


def test_running_text_drops_links_mentions_and_censored_words(
    tmp_path: Path,
) -> None:
    """Emoji and punctuation go too."""
    entries = read(
        "ojikm_korpus",
        tmp_path,
        '{"context": "@ns_bike Ale klei! 😉http://a.fun'
        ' pie*dol, CS:GO e-sport"}',
    )
    assert entries == [
        Entry(word, token=True)
        for word in ("Ale", "klei", "CS", "GO", "e-sport")
    ]


def test_parse_ojikm_post_and_korpus_html() -> None:
    """OJiKM dictionary and corpus parsers extract structured fields."""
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

    korpus_html = (
        "<table><thead><tr><th>Jednostka</th><th>Konteksty</th>"
        "<th>Dostęp</th><th>Źródło</th></tr></thead>"
        "<tr><td><a>galante</a></td>"
        "<td><p>ma być <strong>galante</strong></p></td>"
        "<td>14/07/2021</td>"
        "<td>internet <a href='https://x.test/1'>(link)</a></td></tr>"
        "</table>"
    )
    rows = parse_ojikm_korpus_html(korpus_html)
    assert rows == [
        {
            "id": 1,
            "unit": "galante",
            "context": "ma być galante",
            "accessed": "14/07/2021",
            "source": "internet",
            "source_url": "https://x.test/1",
        }
    ]
