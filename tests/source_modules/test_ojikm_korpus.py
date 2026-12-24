"""Tests of the ojikm_korpus source package."""

from typing import TYPE_CHECKING

from polmorfex.readers import Entry
from polmorfex.source_modules.ojikm_korpus.fetcher import (
    parse_ojikm_korpus_html,
)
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


def test_parse_korpus_html() -> None:
    """The corpus parser extracts structured fields."""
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
