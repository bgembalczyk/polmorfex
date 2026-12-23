"""Helper functions of ``it_english_borrowings``."""

from typing import TYPE_CHECKING

from polmorfex.readers.base import Entry, variants

if TYPE_CHECKING:
    from collections.abc import Iterator


def it_borrowing_entries(
    polonized: str, equivalent: str
) -> Iterator[tuple[Entry, str]]:
    """Normalize loanwords and equivalents with their source fields."""
    equivalents = list(variants(equivalent))
    for word in variants(polonized):
        links = tuple((word, other, "synonym") for other in equivalents)
        yield Entry(word, word, origin="en", links=links), "polonized"
    for word in equivalents:
        yield Entry(word), "polish_equivalent"
