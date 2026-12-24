"""Tests for the one key of a word used by every stage."""

import unicodedata

import pytest

from polmorfex.core.filters import has_reserved_character
from polmorfex.core.morphology import canonical_word, clean_word
from polmorfex.pipeline.parsed_sources import (
    COLUMNS,
    encode,
)
from polmorfex.pipeline.word_relations import (
    parsed_wfn_links,
)
from polmorfex.readers import Entry
from polmorfex.readers.lexical import TabReader
from polmorfex.source_modules.unisegments_metamorphosis.parsers import (
    unisegments_pos,
)
from polmorfex.source_modules.unisegments_metamorphosis.reader import (
    UnisegmentsMetamorphosisReader,
)
from tests.test_helpers import CASES, keys_of_entries, pairs_of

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
    "raw",
    [raw for raw, key in CASES if key],
)
def test_every_stage_derives_the_same_key(raw: str) -> None:
    """Words, relations, pairs and MorphyNet agree on every input."""
    key = canonical_word(raw)
    for stage, found in keys_of_entries(raw).items():
        assert found == {key}, stage


@pytest.mark.parametrize("raw", [raw for raw, key in CASES if not key])
def test_no_stage_keeps_an_empty_key(raw: str) -> None:
    """What is no word gives no row in words, relations or pairs."""
    found = keys_of_entries(raw)
    assert found["words"] == found["relations"] == set()
    assert found["pairs"] == found["morphynet"] == set()


def test_wfn_links_use_the_same_key() -> None:
    """Links of Polish WFN are keyed like words and lemmas."""
    entry = Entry("Do­mu", links=(("Do­mu", "DOM", "derivation"),))
    assert list(parsed_wfn_links([lambda: iter([entry])])) == [("domu", "dom")]


def test_a_form_with_several_lemmas_needs_all_of_them() -> None:
    """One lemma outside the list rejects the pair of every lemma."""
    lemmas = ["Chcieć", " by ", "być"]
    kept, rejected = pairs_of(lemmas, {"chcieć", "by", "być"})
    assert set(kept) == {
        ("chciałabym", "chcieć"),
        ("chciałabym", "by"),
        ("chciałabym", "być"),
    }
    assert not rejected
    kept, rejected = pairs_of(lemmas, {"chcieć", "być"})
    assert not kept
    assert len(rejected) == len(lemmas)


def test_a_lemma_that_is_no_word_is_rejected_by_name() -> None:
    """A lemma without letters is reported, not dropped silently."""
    kept, rejected = pairs_of(["dom", "10"], {"dom", "10"})
    assert not kept
    assert rejected == {("chciałabym", "dom"), ("chciałabym", "10")}
    assert pairs_of([" ", ""], {"dom"}) == ({}, set())


def test_a_source_entry_keeps_its_form_homonym_and_key() -> None:
    """00c stores the source's form and homonym, and the key."""
    entry = TabReader.parse_entry(["Zamek", "zamek:s1", "subst:sg:nom:m3"])
    assert (entry.form, entry.lemma, entry.homonym) == (
        "Zamek",
        "zamek",
        "s1",
    )
    row = encode(Entry("Do­mu", "Dom", homonym="2"), "sgjp")
    named = dict(zip(COLUMNS, row, strict=True))
    assert named["form"] == "Do­mu"
    assert named["form_key"] == "domu"
    assert named["lemma_key"] == "dom"
    assert named["homonym"] == "2"
    assert named["sources"] == "sgjp"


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


def test_unisegments_entries_carry_the_pos_of_each_lemma() -> None:
    """The reader no longer loses the POS of multi-lemma forms."""
    line = "chciałabym\tchcieć|by|być\tVERB|AUX|AUX\tchci + a\t{}"
    entries = list(UnisegmentsMetamorphosisReader.parse_entries([line]))
    assert [(item.lemma, item.pos) for item in entries] == [
        ("chcieć", "V"),
        ("by", "V"),
        ("być", "V"),
    ]
    first = entries[0]
    assert first.inflection is not None
    assert first.inflection[0] == ("chcieć", "by", "być")
    assert all(item.inflection is None for item in entries[1:])
