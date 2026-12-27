"""Fixtures shared by the tests."""

import pytest

from polmorfex.pipeline.source_words import functions
from polmorfex.source_modules.obserwatorium_uw.cleanup import (
    cleaner as uw_cleaner,
)


@pytest.fixture
def unlisted(monkeypatch: pytest.MonkeyPatch) -> None:
    """Export rows without the listed conditions.

    The tests of the writing mechanisms use rows which the user's lists
    would move aside.
    """
    monkeypatch.setattr(functions, "KAIKKI_LISTED_SOURCES", ())
    monkeypatch.setattr(uw_cleaner, "uw_listed", lambda _rows: None)
    monkeypatch.setattr(functions, "LISTED_CONDITIONS", {})
