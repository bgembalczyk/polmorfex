"""Ready-made tuples of filter rules."""

from polmorfex.core.filters.filter_rule import FilterRule
from polmorfex.core.filters.functions import (
    contains_cyrillic,
    contains_non_latin_letter,
    has_reserved_character,
    is_code_or_id,
    is_combining_form,
    is_multiword,
    is_number_with_unit,
    is_roman_numeral,
    is_url_or_email,
    starts_with_punctuation,
    starts_with_symbol,
)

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
    FilterRule(
        name="reserved_character",
        description="Exclude entries holding a joiner (``+`` or ``|``).",
        matches=has_reserved_character,
    ),
)
