"""Named rules that exclude unwanted items."""

import re
import unicodedata
from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable


@dataclass(frozen=True, slots=True)
class FilterRule:
    """Named exclusion rule applied to collected stage items."""

    name: str
    description: str
    matches: Callable[[str], bool]
    # Word list only: keep a word a dictionary has, and keep the log of
    # removed words out of Git because it may hold personal data.
    spares_listed: bool = False
    local_only: bool = False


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


URL = re.compile(
    r"https?:|://|www\.|\S@\S|^@"
    r"|\.(?:pl|com|net|org|eu|de|ru|uk|info|io|tv|biz|gov|edu)(?:[/:?]|$)"
)
NUMBER = r"\d+(?:[.,]\d+)?"
UNITS = (
    "mm|cm|nm|km|m|dag|kg|mg|g|t|ml|l|ha|zł|zl|gr|pln|usd|eur|mln|mld|tys|k|"
    "kw|mw|gw|w|v|mah|ah|khz|mhz|ghz|hz|kb|mb|gb|tb|px|p|x|kmh|km/h|mph|"
    "sek|s|min|h|godz|lat|r|%"
)
NUMBER_WITH_UNIT = re.compile(rf"{NUMBER}(?:[-x]{NUMBER})?-?(?:{UNITS})\.?")
# A number with an ending or a second part: ``5ty``, ``10-latek``.
NUMBER_WORD = re.compile(
    rf"{NUMBER}(?:-{NUMBER})?-?[^\W\d_]+(?:-[^\W\d_]+)*\.?"
)
# Leetspeak swaps a letter or two for look-alike digits.
LEET_DIGITS = re.compile(r"[013457]{1,2}")
ROMAN = re.compile(
    r"(?=[ivxlcdm]{2})m{0,3}(?:cm|cd|d?c{0,3})"
    r"(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})"
)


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


WORD_LIST_FILTERS: tuple[FilterRule, ...] = (
    *STANDARD_FILTERS,
    FilterRule(
        name="url_or_email",
        description="Exclude web and e-mail addresses and account names.",
        matches=is_url_or_email,
        spares_listed=True,
        local_only=True,
    ),
    FilterRule(
        name="code_or_id",
        description="Exclude model numbers, identifiers and account names.",
        matches=is_code_or_id,
        spares_listed=True,
        local_only=True,
    ),
    FilterRule(
        name="number_with_unit",
        description="Exclude numbers glued to a unit of measure.",
        matches=is_number_with_unit,
        spares_listed=True,
    ),
    FilterRule(
        name="roman_numeral",
        description="Exclude Roman numerals that no dictionary lists.",
        matches=is_roman_numeral,
        spares_listed=True,
    ),
    FilterRule(
        name="combining_form",
        description="Exclude parts of words ending or starting in a hyphen.",
        matches=is_combining_form,
    ),
    FilterRule(
        name="multiword",
        description="Exclude entries of more than one word.",
        matches=is_multiword,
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
