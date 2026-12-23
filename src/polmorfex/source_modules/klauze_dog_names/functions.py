"""Helper functions of ``klauze_dog_names``."""

from typing import TYPE_CHECKING

from polmorfex.readers.base import Entry, single_word

if TYPE_CHECKING:
    from collections.abc import Iterator


def dog_name_entries(
    name: str, gloss: str, kind: str, affix: str
) -> Iterator[Entry]:
    """Normalize a dog breed name and its potential derivation."""
    if word := single_word(name):
        suffix = f"{affix.removeprefix('-')}:suffix" if affix else ""
        base = single_word(gloss) if kind.startswith("sufiksacja") else ""
        links = ((word, base, "derivation"),) if base else ()
        yield Entry(word, word, qualifiers="slang", affix=suffix, links=links)
