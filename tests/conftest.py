"""Fixtures shared by the tests."""

import pytest

from polmorfex.pipeline.source_words import functions


@pytest.fixture
def unlisted(monkeypatch: pytest.MonkeyPatch) -> None:
    """Export rows without the listed conditions.

    The tests of the writing mechanisms use rows which the user's lists
    would move aside.
    """
    monkeypatch.setattr(functions, "KAIKKI_LISTED_SOURCES", ())
    monkeypatch.setattr(functions, "uw_listed", lambda _rows: None)
    monkeypatch.setattr(functions, "LISTED_CONDITIONS", {})
