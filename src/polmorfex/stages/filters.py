"""Named rules that exclude unwanted items."""

import unicodedata
from dataclasses import dataclass
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable


@dataclass(frozen=True, slots=True)
class FilterRule:
    """Named exclusion rule applied to collected stage items."""

    name: str
    description: str
    matches: Callable[[str], bool]


def contains_cyrillic(item: str) -> bool:
    """Return True if ``item`` contains any Cyrillic character."""
    if item.isascii():
        return False
    return any(
        not ch.isascii() and "CYRILLIC" in unicodedata.name(ch, "")
        for ch in item
    )


def contains_non_latin_letter(item: str) -> bool:
    """Return True if ``item`` contains any non-Latin letter."""
    if item.isascii():
        return False
    return any(
        not ch.isascii()
        and ch.isalpha()
        and "LATIN" not in unicodedata.name(ch, "")
        for ch in item
    )


def starts_with_punctuation(item: str) -> bool:
    """Return True if ``item`` starts with Unicode punctuation."""
    return bool(item) and unicodedata.category(item[0]).startswith("P")


def starts_with_symbol(item: str) -> bool:
    """Return True if ``item`` starts with a Unicode symbol."""
    return bool(item) and unicodedata.category(item[0]).startswith("S")


STANDARD_FILTERS: tuple[FilterRule, ...] = (
    FilterRule(
        name="contains_cyrillic",
        description="Exclude entries containing any Cyrillic character.",
        matches=contains_cyrillic,
    ),
    FilterRule(
        name="contains_non_latin_letter",
        description="Exclude entries containing any non-Latin letter.",
        matches=contains_non_latin_letter,
    ),
    FilterRule(
        name="starts_with_punctuation",
        description="Exclude entries starting with Unicode punctuation.",
        matches=starts_with_punctuation,
    ),
    FilterRule(
        name="starts_with_symbol",
        description="Exclude entries starting with a Unicode symbol.",
        matches=starts_with_symbol,
    ),
)


class RemovedRule[K](NamedTuple):
    """Items removed by one rule."""

    name: str
    description: str
    matches: list[tuple[K, int]]


def apply_filters[K](
    ordered: Iterable[tuple[K, int]],
    filters: tuple[FilterRule, ...],
    word_of: Callable[[K], str],
) -> tuple[list[tuple[K, int]], list[RemovedRule[K]]]:
    """Split items into kept ones and per-rule removed ones."""
    removed: list[RemovedRule[K]] = [
        RemovedRule(rule.name, rule.description, []) for rule in filters
    ]
    kept: list[tuple[K, int]] = []
    for item, mask in ordered:
        word = word_of(item)
        excluded = False
        for rule, bucket in zip(filters, removed, strict=True):
            if rule.matches(word):
                bucket.matches.append((item, mask))
                excluded = True
        if not excluded:
            kept.append((item, mask))
    return kept, removed
