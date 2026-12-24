"""Splitting slang headwords into words."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words.functions import text
from polmorfex.readers.base.entry import Entry
from polmorfex.readers.base.functions import variants

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.types import Row


def slang_headword(headword: str) -> Iterator[Entry]:
    """Split a slang headword into single-word entries."""
    for word in variants(headword, "/"):
        # ``w/e`` splits into letters; a hyphen starts a suffix.
        if len(word) > 1 and not word.startswith("-"):
            yield Entry(word, word, qualifiers="slang")


def slang(row: Row) -> Iterator[Entry]:
    """Parse a slang headword row into entries."""
    yield from slang_headword(text(row, "word"))
