"""Splitting running text into words and normalizing tokens."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words.functions import text
from polmorfex.readers.base.entry import Entry
from polmorfex.source_modules._families.token_corpora.constants import (
    NOT_TEXT,
    WORD,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.types import Row


def tokens(body: str) -> Iterator[Entry]:
    """Split running text into counted words."""
    for word in WORD.findall(NOT_TEXT.sub(" ", body)):
        # An underscore is left by account names and hashtags.
        if "_" not in word:
            yield Entry(word, token=True)


def token(row: Row) -> Iterator[Entry]:
    """Parse the tokens of the word of ``row``."""
    yield from tokens(text(row, "word"))
