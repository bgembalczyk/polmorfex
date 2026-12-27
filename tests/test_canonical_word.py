"""Tests for the one key of a word used by every stage."""

import unicodedata

import pytest

from polmorfex.core.filters import has_reserved_character
from polmorfex.core.morphology import canonical_word, clean_word
from polmorfex.source_modules.unisegments_metamorphosis.parsers import (
    unisegments_pos,
)
from tests.helpers import CASES

# Input and the key it must get; ``""`` means no key.


@pytest.mark.parametrize(("raw", "key"), CASES)
def test_the_key_of_a_word(raw: str, key: str) -> None:
    """Every kind of input gets the key this stage says it has."""
    assert canonical_word(raw) == key
    assert unicodedata.is_normalized("NFC", canonical_word(raw))


def test_composed_and_decomposed_letters_have_one_key() -> None:
    """NFD and NFC spellings of a Polish word are the same word."""
    composed = unicodedata.normalize("NFC", "żółć")
    decomposed = unicodedata.normalize("NFD", "żółć")
    assert composed != decomposed
    assert canonical_word(decomposed) == canonical_word(composed) == "żółć"
    assert clean_word(decomposed) == composed


def test_joiners_stay_in_the_key_and_are_removed_by_name() -> None:
    """``+`` and ``|`` are not hidden: Stage 01 reports them."""
    assert has_reserved_character(canonical_word("c+a"))
    assert has_reserved_character(canonical_word("a|b"))
    assert not has_reserved_character(canonical_word("i/lub"))


@pytest.mark.parametrize(
    ("upos", "count", "tags"),
    [
        ("VERB|AUX|AUX", 3, ["V", "V", "V"]),
        ("NOUN|ADJ", 2, ["N", "J"]),
        ("NOUN", 2, ["N", "N"]),
        ("PART|VERB", 2, ["", "V"]),
        ("VERB|AUX", 3, ["", "", ""]),
        ("", 1, [""]),
    ],
)
def test_unisegments_pos_follows_the_lemmas(
    upos: str, count: int, tags: list[str]
) -> None:
    """Each lemma of a form gets its own UPOS, or none if unclear."""
    assert unisegments_pos(upos, count) == tags
