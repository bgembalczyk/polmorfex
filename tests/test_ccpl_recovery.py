"""Tests for the tokens recovered from CCPL documents with errors."""

import json

from polmorfex.source_modules.ccpl.table import (
    TOKEN_ROWS,
    recover_tokens,
    split_record,
)
from polmorfex.source_modules.ccpl.table.constants import ORTH
from tests.test_helpers import ccpl_recovery_forms, tok


def test_each_token_is_read_on_its_own() -> None:
    """A broken token does not take its neighbours with it."""
    xml = (
        "<sentence>" + tok("a", "a", "qub") + "<tok>\n <orth>M</orth>\n"
        '<lex disamb="1"><base>M/base><ctag>x</ctag></lex>\n</tok>\n'
        + tok("b", "b", "qub")
        + "</sentence>"
    )
    found = recover_tokens(xml)
    assert ccpl_recovery_forms(found) == ["a", "M", "b"]
    assert [item.analysed for item in found] == [True, False, True]
    assert found[1].token["lex.base"] == found[1].token["lex.ctag"] == []
    assert found[0].token["lex.base"] == ["a"]


def test_a_token_that_lacks_only_its_end_tag_keeps_its_analysis() -> None:
    """The next ``tok`` shows where it ends, and ``ns`` is not lost."""
    xml = (
        "<sentence><tok><orth>@www</orth>"
        '<lex disamb="1"><base>@www</base><ctag>subst</ctag></lex>'
        "<ns/>" + tok("b", "b", "qub") + "</sentence>"
    )
    found = recover_tokens(xml)
    assert ccpl_recovery_forms(found) == ["@www", "b"]
    assert [item.analysed for item in found] == [True, True]
    assert [item.ns for item in found] == [True, False]


def test_entities_are_unescaped_and_no_form_is_repeated() -> None:
    """The form of a token that is only known by its ``orth``."""
    xml = "<sentence><tok><orth>a&amp;b</orth></sentence>"
    assert ccpl_recovery_forms(recover_tokens(xml)) == ["a&b"]


def test_the_orth_pattern_matches_and_substitutes() -> None:
    """The recovery pattern reads its group and substitutes with it."""
    match = ORTH.search("<orth>kupiła</orth>")
    assert match is not None
    assert match.group(1) == "kupiła"
    assert ORTH.search("<orth></orth>") is not None
    assert ORTH.sub(r"[\1]", "x<orth>a&amp;b</orth>") == "x[a&amp;b]"


def test_verb_forms_are_merged_inside_a_closed_sentence() -> None:
    """``kupiła`` and ``m`` are one form if the sentence is closed."""
    xml = (
        "<sentence>"
        "<tok><orth>kupiła</orth>"
        '<lex disamb="1"><base>kupić</base>'
        "<ctag>praet:sg:f:perf</ctag></lex></tok><ns/>"
        "<tok><orth>m</orth>"
        '<lex disamb="1"><base>być</base>'
        "<ctag>aglt:sg:pri:imperf:nwok</ctag></lex></tok>"
        "{end}"
    )
    merged = recover_tokens(xml.format(end="</sentence>"))
    assert ccpl_recovery_forms(merged) == ["kupiłam"]
    assert merged[0].token["segments.orth"][0] == "kupiła"
    # A sentence without its end tag is not confirmed: no merge.
    assert ccpl_recovery_forms(recover_tokens(xml.format(end=""))) == [
        "kupiła",
        "m",
    ]


def test_verb_forms_are_not_merged_across_sentences() -> None:
    """The end of the sentence stands between the two tokens."""
    xml = (
        "<sentence><tok><orth>kupiła</orth>"
        '<lex disamb="1"><base>kupić</base>'
        "<ctag>praet:sg:f:perf</ctag></lex></tok></sentence>"
        "<sentence><tok><orth>m</orth>"
        '<lex disamb="1"><base>być</base>'
        "<ctag>aglt:sg:pri:imperf:nwok</ctag></lex></tok></sentence>"
    )
    assert ccpl_recovery_forms(recover_tokens(xml)) == ["kupiła", "m"]


def test_a_broken_document_has_rows_like_any_other() -> None:
    """The rows have no error and keep the order of the tokens."""
    record = {
        "parse_error": "mismatched tag",
        "raw_xml": "<sentence>"
        + tok("a", "a", "qub")
        + "<ns/>"
        + tok("b", "b", "qub")
        + "</sentence>",
    }
    cells = {"record": json.dumps(record), "dataset": "ccpl"}
    rows = TOKEN_ROWS.explode(split_record(cells), 1)
    assert [r["orth"] for r in rows] == ['"a"', '"b"']
    assert [r["ns"] for r in rows] == ["true", "false"]
    assert [r["lex.base"] for r in rows] == ['["a"]', '["b"]']
