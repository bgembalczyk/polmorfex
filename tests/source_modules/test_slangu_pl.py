"""Tests of the slangu_pl source package."""

from typing import TYPE_CHECKING

from polmorfex.readers import Entry
from polmorfex.source_modules.slangu_pl.fetcher import parse_slangu_entry
from tests.test_helpers import read

if TYPE_CHECKING:
    from pathlib import Path

MIN_EXPECTED_SLANGU_TAGS = 2


def test_slangu_reads_headwords_only(tmp_path: Path) -> None:
    """Tags and meaning labels are metadata."""
    entries = read(
        "slangu_pl",
        tmp_path,
        '{"headword": "Baka", "tags": ["Japonia"], "meaning_labels": ["X"]}',
    )
    assert entries == [Entry("Baka", "Baka", qualifiers="slang")]


def test_parse_slangu_entry_handles_present_and_redirected() -> None:
    """Slangu parser handles valid entries and skips home redirects."""
    assert (
        parse_slangu_entry(
            412, "<h1>Słownik Slangu.pl</h1>", "https://www.slangu.pl/"
        )
        is None
    )
    html_doc = (
        '<h1>Baka</h1><span id="data">2009-08-10 02:05</span>'
        '<div id="znaczenie"><a href="z1">Głupek</a></div>'
        '<div id="tag"><a href="t1">Narkotyki</a> '
        '<a href="t2">Japonia</a></div>'
        '<div class="op"><ol><li>Definicja 1.</li></ol></div>'
        '<div class="op2"><ul><li>Przykład 1.</li></ul></div>'
    )
    record = parse_slangu_entry(
        1, html_doc, "https://www.slangu.pl/definicja,1,x"
    )
    assert record is not None
    assert record["headword"] == "Baka"
    assert len(record["tags"]) == MIN_EXPECTED_SLANGU_TAGS
    assert record["meaning_labels"] == ["Głupek"]
    assert record["definition"] == "Definicja 1."
    assert record["examples"] == "Przykład 1."
