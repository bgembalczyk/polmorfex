"""Tests for the words that put a record in the sample."""

import json

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.sampling import in_canary_sample
from polmorfex.pipeline.sample_words import (
    in_sample,
    record_words,
    row_words,
    sample_key,
)


def sentence(*tokens: tuple[str, str, str]) -> dict[str, object]:
    """Return the 00a record of a CCPL sentence of ``tokens``."""
    children: list[dict[str, object]] = []
    for form, base, ctag in tokens:
        children.append(
            {
                "tag": "tok",
                "children": [
                    {"tag": "orth", "text": form},
                    {
                        "tag": "lex",
                        "attributes": {"disamb": "1"},
                        "children": [
                            {"tag": "base", "text": base},
                            {"tag": "ctag", "text": ctag},
                        ],
                    },
                ],
            }
        )
        children.append({"tag": "ns"})
    return {
        "record": {"tag": "sentence", "children": children[:-1]},
    }


def test_the_word_of_a_record_is_the_one_of_its_field() -> None:
    """A form, a headword or both words of a pair name the record."""
    assert record_words("sgjp", {"form": "kota", "lemma": "kot"}) == ["kota"]
    assert record_words("kaikki_plwiktionary", {"word": "kot"}) == ["kot"]
    pair = {"source_word": "słowo", "target_word": "słownik"}
    assert record_words("morphynet", pair) == ["słowo", "słownik"]


def test_listed_cells_are_split_into_words() -> None:
    """Prefixes name their variants and examples as well."""
    record = {"prefix": "a", "variants": "an", "examples": "aspołeczny,-,x/y"}
    assert record_words("wiktionary_prefixes", record) == [
        "a",
        "an",
        "aspołeczny",
        "x",
        "y",
    ]


def test_a_record_without_a_word_is_ordered_by_its_fallback() -> None:
    """A synset has no word, so its ``id`` keys it."""
    assert record_words("plwordnet", {"id": "syn-1", "record": {}}) == []
    assert sample_key([], "syn-1") == "syn-1"
    assert sample_key(["kot", "pies"], "syn-1") == "kot"


def test_ccpl_sentence_has_the_forms_stage_00b_makes() -> None:
    """``kupiła`` + ``m`` is the word ``kupiłam`` in both stages."""
    record = sentence(
        ("kupiła", "kupić", "praet:sg:f:perf"),
        ("m", "być", "aglt:sg:pri:imperf:nwok"),
    )
    assert record_words("ccpl", record) == ["kupiłam"]


def test_ccpl_document_that_does_not_parse_has_its_recovered_words() -> None:
    """The words of a broken document are those of its tokens."""
    record = {
        "record": {
            "parse_error": "x",
            "raw_xml": "<tok><orth>kot</orth></tok><tok><orth>a&amp;b</orth>",
        }
    }
    assert record_words("ccpl", record) == ["kot", "a&b"]


def test_a_row_of_tokens_has_the_word_of_its_token() -> None:
    """The cell of a token is JSON in the tables of Stage 00b."""
    cells = {"orth": json.dumps("kupiłam"), "lex.base": '["kupić"]'}
    assert row_words("ccpl", cells, {"orth"}) == ["kupiłam"]
    assert row_words("nkjp1m", {"tokens": '"kot"'}, {"tokens"}) == ["kot"]
    assert row_words("sgjp", {"form": "kota"}, set()) == ["kota"]


def test_a_record_is_in_the_sample_if_any_of_its_words_is() -> None:
    """One sampled word is enough."""
    sampled = next(
        word
        for word in (f"słowo{number}" for number in range(10**6))
        if in_canary_sample(word, SAMPLE_MODULUS)
    )
    assert in_sample(["nie", sampled])
    assert not in_sample([])


def test_a_dash_is_a_word_for_a_token_and_no_word_in_a_list() -> None:
    """``-`` as a token of a corpus is sampled like any other form."""
    assert row_words("ccpl", {"orth": '"-"'}, {"orth"}) == ["-"]
    assert row_words("nkjp1m", {"tokens": '"-"'}, {"tokens"}) == ["-"]
    assert record_words("nkjp1m", {"tokens": ["-", "a"]}) == ["-", "a"]
    prefix = {"prefix": "a", "variants": "-", "examples": "-,b"}
    assert record_words("wiktionary_prefixes", prefix) == ["a", "b"]
