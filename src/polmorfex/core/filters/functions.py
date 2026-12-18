"""Predicates for filter rules and ``apply_filters``."""

import re
import unicodedata
from functools import cache
from typing import TYPE_CHECKING

from polmorfex.core.filters.constants import (
    LEET_DIGITS,
    NUMBER_WITH_UNIT,
    NUMBER_WORD,
    ROMAN,
    URL,
)
from polmorfex.core.filters.removed_rule import RemovedRule

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from polmorfex.core.filters.filter_rule import FilterRule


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


def contains_cyrillic(item: str) -> bool:
    """Return True if ``item`` contains any Cyrillic character."""
    if item.isascii():
        return False
    return any(map(is_cyrillic_letter, item))


def contains_non_latin_letter(item: str) -> bool:
    """Return True if ``item`` contains any non-Latin letter."""
    if item.isascii():
        return False
    return any(map(is_non_latin_letter, item))


def starts_with_punctuation(item: str) -> bool:
    """Return True if ``item`` starts with Unicode punctuation."""
    return bool(item) and unicodedata.category(item[0]).startswith("P")


def starts_with_symbol(item: str) -> bool:
    """Return True if ``item`` starts with a Unicode symbol."""
    return bool(item) and unicodedata.category(item[0]).startswith("S")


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
        and sum(ch.isalpha() for ch in item) >= 3  # noqa: PLR2004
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
