"""Named rules that exclude unwanted items."""

from polmorfex.core.filters.constants import (
    LEET_DIGITS,
    NUMBER,
    NUMBER_WITH_UNIT,
    NUMBER_WORD,
    ROMAN,
    UNITS,
    URL,
)
from polmorfex.core.filters.filter_rule import (
    FilterRule,
)
from polmorfex.core.filters.functions import (
    any_char,
    apply_filters,
    contains_cyrillic,
    contains_non_latin_letter,
    has_reserved_character,
    is_code_or_id,
    is_combining_form,
    is_cyrillic_letter,
    is_leet,
    is_multiword,
    is_non_latin_letter,
    is_number_with_unit,
    is_roman_numeral,
    is_url_or_email,
    starts_with_category,
    starts_with_punctuation,
    starts_with_symbol,
)
from polmorfex.core.filters.removed_rule import (
    RemovedRule,
)
from polmorfex.core.filters.rule_sets import (
    STANDARD_FILTERS,
    WORD_LIST_FILTERS,
)

__all__ = [
    "LEET_DIGITS",
    "NUMBER",
    "NUMBER_WITH_UNIT",
    "NUMBER_WORD",
    "ROMAN",
    "STANDARD_FILTERS",
    "UNITS",
    "URL",
    "WORD_LIST_FILTERS",
    "FilterRule",
    "RemovedRule",
    "any_char",
    "apply_filters",
    "contains_cyrillic",
    "contains_non_latin_letter",
    "has_reserved_character",
    "is_code_or_id",
    "is_combining_form",
    "is_cyrillic_letter",
    "is_leet",
    "is_multiword",
    "is_non_latin_letter",
    "is_number_with_unit",
    "is_roman_numeral",
    "is_url_or_email",
    "starts_with_category",
    "starts_with_punctuation",
    "starts_with_symbol",
]
