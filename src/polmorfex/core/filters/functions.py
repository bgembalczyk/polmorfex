"""Predicates for filter rules and ``apply_filters``."""

import re
import unicodedata
from functools import cache
from typing import TYPE_CHECKING

from polmorfex.core.filters.constants import (
    LEET_DIGITS,
    LEET_MIN_LETTERS,
    NUMBER_WITH_UNIT,
    NUMBER_WORD,
    ROMAN,
    URL,
)
from polmorfex.core.filters.rules import RemovedRule
from polmorfex.core.morphology import RESERVED

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from polmorfex.core.filters.rules import FilterRule


# Cached per character: looking names up for every word is slow.
@cache
def is_cyrillic_letter(ch: str) -> bool:
    """Return True if ``ch`` is a Cyrillic character."""
    return not ch.isascii() and "CYRILLIC" in unicodedata.name(ch, "")


@cache
def is_non_latin_letter(ch: str) -> bool:
    """Return True if ``ch`` is a non-Latin alphabetic character."""
    return (
        not ch.isascii()
        and ch.isalpha()
        and "LATIN" not in unicodedata.name(ch, "")
    )


def any_char(item: str, test: Callable[[str], bool]) -> bool:
    """Return True if ``test`` holds for any character of ``item``."""
    if item.isascii():
        return False
    return any(map(test, item))


def starts_with_category(item: str, category: str) -> bool:
    """Return True if ``item`` starts in Unicode ``category``."""
    return bool(item) and unicodedata.category(item[0]).startswith(category)


def contains_cyrillic(item: str) -> bool:
    """Return True if ``item`` contains any Cyrillic character."""
    return any_char(item, is_cyrillic_letter)


def contains_non_latin_letter(item: str) -> bool:
    """Return True if ``item`` contains any non-Latin letter."""
    return any_char(item, is_non_latin_letter)


def starts_with_punctuation(item: str) -> bool:
    """Return True if ``item`` starts with Unicode punctuation."""
    return starts_with_category(item, "P")


def starts_with_symbol(item: str) -> bool:
    """Return True if ``item`` starts with a Unicode symbol."""
    return starts_with_category(item, "S")


def is_url_or_email(item: str) -> bool:
    """Return True for web and e-mail addresses and ``@`` mentions."""
    return URL.search(item) is not None


def is_number_with_unit(item: str) -> bool:
    """Return True for amounts such as ``200m`` or ``1700zł``."""
    return NUMBER_WITH_UNIT.fullmatch(item) is not None


def is_leet(item: str) -> bool:
    """Return True if ``item`` looks like leetspeak with digit swaps."""
    return (
        "." not in item
        and "/" not in item
        and sum(ch.isalpha() for ch in item) >= LEET_MIN_LETTERS
        and all(map(LEET_DIGITS.fullmatch, re.findall(r"\d+", item)))
        # ``top10`` ends in a number; ``pizd3`` in a letter's stand-in.
        and re.search(r"\d\d$", item) is None
    )


def is_code_or_id(item: str) -> bool:
    """Return True for model numbers, identifiers and account names.

    Words with digits are kept when they read as a number with an ending
    or as leetspeak.
    """
    return (
        any(ch.isdigit() for ch in item)
        and NUMBER_WORD.fullmatch(item) is None
        and not is_leet(item)
    )


def is_roman_numeral(item: str) -> bool:
    """Return True for a Roman numeral of two letters or more."""
    return ROMAN.fullmatch(item) is not None


def is_combining_form(item: str) -> bool:
    """Return True for a word part, with a hyphen where it joins."""
    return item.startswith("-") or item.endswith("-")


def is_multiword(item: str) -> bool:
    """Return True if ``item`` holds more than one word."""
    return " " in item or "_" in item


def has_reserved_character(item: str) -> bool:
    """Return True if ``item`` holds a joiner of the later tables."""
    return not RESERVED.isdisjoint(item)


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
            if rule.excludes(word):
                bucket.matches.append((item, mask))
                excluded = True
        if not excluded:
            kept.append((item, mask))
    return kept, removed
