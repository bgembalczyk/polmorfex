"""Helpers for the source-words tests (REF-426)."""

import pytest

from polmorfex.core.source_flags import SPECS_BY_ID, SourceSpec


@pytest.fixture
def demo_source(monkeypatch: pytest.MonkeyPatch) -> None:
    """Register a stand-in corpus of sentences in JSON cells."""
    monkeypatch.setitem(
        SPECS_BY_ID._items,  # noqa: SLF001
        "demo",
        SourceSpec.of("demo"),
    )
