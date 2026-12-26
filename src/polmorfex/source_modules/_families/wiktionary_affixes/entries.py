"""Affix entries of the two Wiktionary affix-list sources."""

from typing import TYPE_CHECKING

from polmorfex.readers.base import Entry, single_word

if TYPE_CHECKING:
    from collections.abc import Iterator


def wiktionary_affix_entries(
    name: str, examples: str, kind: str
) -> Iterator[Entry]:
    """Normalize the examples attached to one affix."""
    for word in examples.split(","):
        if word != "-" and single_word(word):
            yield Entry(single_word(word), affix=f"{name}:{kind}")
