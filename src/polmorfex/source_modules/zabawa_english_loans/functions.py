"""Helper functions of ``zabawa_english_loans``."""

from typing import TYPE_CHECKING

from polmorfex.readers.base import Entry, variants

if TYPE_CHECKING:
    from collections.abc import Iterator


def loan_entries(value: str) -> Iterator[Entry]:
    """Normalize variants of English lexical loans."""
    for word in variants(value):
        yield Entry(word, word, origin="en")
