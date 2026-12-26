"""Helper functions of ``plwordnet``."""

from typing import TYPE_CHECKING

from polmorfex.readers.base import Entry
from polmorfex.source_modules.plwordnet.constants import (
    PLWN_DC_TYPE,
    PLWN_OTHER_FAMILY,
    PLWN_SENSE_RELATIONS,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from xml.etree.ElementTree import Element


def plwn_sense_relation(elem: Element) -> str:
    """Map a plWordNet ``<SenseRelation>`` element to a relation."""
    rel_type = elem.attrib.get("relType", "")
    if relation := PLWN_SENSE_RELATIONS.get(rel_type):
        return relation
    if (
        rel_type == "other"
        and elem.attrib.get(PLWN_DC_TYPE) in PLWN_OTHER_FAMILY
    ):
        return "family"
    return ""


def plwn_links(
    sense_word: dict[str, str],
    # ``(word, sense ID, relation)``; the target is not yet a word.
    sense_rels: list[tuple[str, str, str]],
    synset_words: dict[str, list[str]],
    hypernyms: list[tuple[str, str]],
) -> Iterator[Entry]:
    """Yield link-only ``Entry`` rows resolved from plWordNet tables."""
    for word, target, relation in sense_rels:
        if other := sense_word.get(target):
            yield Entry("", links=((word, other, relation),))
    for words in synset_words.values():
        unique = sorted(set(words))
        if len(unique) > 1:
            pairs = tuple(
                (first, second, "synonym")
                for idx, first in enumerate(unique)
                for second in unique[idx + 1 :]
            )
            yield Entry("", links=pairs)
    yield from plwn_hypernym_links(synset_words, hypernyms)


def plwn_hypernym_links(
    synset_words: dict[str, list[str]], hypernyms: list[tuple[str, str]]
) -> Iterator[Entry]:
    """Resolve synset hypernyms to links between their words."""
    for source, target in hypernyms:
        if others := synset_words.get(target):
            pairs = tuple(
                (word, other, "hypernym")
                for word in synset_words[source]
                for other in others
            )
            yield Entry("", links=pairs)
