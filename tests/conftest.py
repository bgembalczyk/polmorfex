"""Fixtures shared by the tests."""

import pytest

from polmorfex.pipeline.source_words import functions


@pytest.fixture
def unlisted(monkeypatch: pytest.MonkeyPatch) -> None:
    """Export Kaikki rows without the listed deferral conditions.

    The tests of the writing mechanisms use rows which the lists of
    ``kaikki_deferral`` would move aside.
    """
    monkeypatch.setattr(functions, "KAIKKI_LISTED_SOURCES", ())
