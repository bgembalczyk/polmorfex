"""Tests for strict Stage 00b deferral rules on CCPL tokens."""

from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.pipeline.singleton_lists import (
    DEFER_COLUMNS_COLUMN,
    DEFER_REASON_COLUMN,
    MULTI_ELEMENT_REASON,
    SPARSE_COLUMN_REASON,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.source_modules.ccpl.cleanup.constants import (
    CTAG_RE,
    REPEATED_RE,
)
from polmorfex.source_modules.ccpl.cleanup.functions import (
    ccpl_deferral_hit,
    ccpl_sentence_contexts,
)
from polmorfex.source_modules.ccpl.cleanup.token_context import (
    CcplTokenContext,
)
from tests.helpers import ccpl_token_row, load_yaml_mapping, write_raw_jsonl
from tests.helpers import singleton_lists_write_manifest as write_manifest

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("row", "ctx", "expected_reason"),
    [
        (
            ccpl_token_row(None, "a", "subst:sg:nom:m1"),
            None,
            "ccpl_broken_token",
        ),
        (
            ccpl_token_row("", "a", "subst:sg:nom:m1"),
            None,
            "ccpl_broken_token",
        ),
        (ccpl_token_row("kot", [], []), None, "ccpl_broken_token"),
        (
            ccpl_token_row(
                "pachnące", "pachnieć", "\tpact:sg:acc:n:imperf:aff"
            ),
            None,
            "ccpl_malformed_ctag",
        ),
        (
            ccpl_token_row("bank", "bank", "#subst:sg:acc:m3"),
            None,
            "ccpl_malformed_ctag",
        ),
        (
            ccpl_token_row("deild", "deilid", "ing"),
            None,
            "ccpl_malformed_ctag",
        ),
        (ccpl_token_row(".", ".", "interp"), None, "ccpl_interp"),
        (ccpl_token_row("-Link", "-Link", "blank"), None, "ccpl_blank"),
        (
            ccpl_token_row("TP", "TP", "subst:sg:nom:m3"),
            CcplTokenContext(next_is_blank=True),
            "ccpl_truncated_blank_head",
        ),
        (
            ccpl_token_row("@user", "@user", "subst:sg:nom:m1"),
            None,
            "ccpl_anonymization_placeholder",
        ),
        (
            ccpl_token_row("10", "10", "adja"),
            None,
            "ccpl_non_alphabetic",
        ),
        (
            ccpl_token_row("привет", "привет", "subst:sg:nom:m3"),
            None,
            "ccpl_non_latin_script",
        ),
        (
            ccpl_token_row("kot\ufe0f", "kot", "subst:sg:nom:m2"),
            None,
            "ccpl_control_or_combining_char",
        ),
        (
            ccpl_token_row("foo", "foo", "xxx"),
            None,
            "ccpl_foreign_xxx",
        ),
        (
            ccpl_token_row("bar", "bar", "ign"),
            None,
            "ccpl_unknown_ign",
        ),
        (
            ccpl_token_row("www.example.pl", "example", "subst:sg:nom:m3"),
            None,
            "ccpl_url_or_email",
        ),
        (
            ccpl_token_row("48h", "48h", "subst:sg:nom:m3"),
            None,
            "ccpl_number_with_unit",
        ),
        (
            ccpl_token_row("1080x1920", "1080x1920", "subst:sg:nom:m3"),
            None,
            "ccpl_code_or_id",
        ),
        (
            ccpl_token_row("bio-", "bio-", "adja"),
            None,
            "ccpl_combining_form",
        ),
        (
            ccpl_token_row("a_b", "a_b", "subst:sg:nom:m3"),
            None,
            "ccpl_multiword",
        ),
        (
            ccpl_token_row("a+b", "a+b", "subst:sg:nom:m3"),
            None,
            "ccpl_reserved_character",
        ),
        (
            ccpl_token_row("500plus", "plus", "subst:sg:nom:m3"),
            None,
            "ccpl_contains_digit",
        ),
        (
            ccpl_token_row("RAM-u", "ram", "subst:sg:gen:m3"),
            None,
            "ccpl_orth_punctuation_or_symbol",
        ),
        (
            ccpl_token_row("pendrive", "pen drive", "subst:sg:nom:m3"),
            None,
            "ccpl_multiword_or_punct_base",
        ),
        (
            ccpl_token_row("xD", "xd", "interj"),
            None,
            "ccpl_emoticon",
        ),
        (
            ccpl_token_row("bummmm", "bum", "interj"),
            None,
            "ccpl_repeated_letters",
        ),
        (
            ccpl_token_row("XII", "xii", "num:pl:nom:m1:congr"),
            None,
            "ccpl_roman_numeral",
        ),
        (
            ccpl_token_row("np", "naprzykład", "brev:pun"),
            None,
            "ccpl_abbreviation",
        ),
        (
            ccpl_token_row("x", "x", "subst:sg:nom:m3"),
            None,
            "ccpl_single_letter_non_functional",
        ),
        (
            ccpl_token_row("wieszwiecej", "wieszwiecej", "subst:sg:nom:m3"),
            CcplTokenContext(prev_is_hash_ns=True),
            "ccpl_hashtag_token",
        ),
        (
            ccpl_token_row("mBank", "mbank", "subst:sg:nom:m3"),
            None,
            "ccpl_camelcase",
        ),
        (
            ccpl_token_row("PKO", "PKO", "subst:sg:nom:m3"),
            None,
            "ccpl_allcaps_base",
        ),
        (
            ccpl_token_row("Warszawie", "Warszawa", "subst:sg:loc:f"),
            None,
            "ccpl_proper_name_base",
        ),
        (
            ccpl_token_row("juz", "już", "qub"),
            None,
            "ccpl_missing_diacritics",
        ),
        (
            ccpl_token_row("byc", "być", "inf:imperf"),
            None,
            "ccpl_missing_diacritics",
        ),
        (
            ccpl_token_row("googlowałeś", "googlowałeś", "praet:sg:m1:imperf"),
            None,
            "ccpl_unlemmatized_past",
        ),
    ],
)
def test_ccpl_deferral_rules(
    row: dict[str, str],
    ctx: CcplTokenContext | None,
    expected_reason: str,
) -> None:
    """Every strict CCPL rule yields its expected ``defer_reason``."""
    reason, cols = ccpl_deferral_hit(row, ctx)
    assert reason == expected_reason
    assert cols


@pytest.mark.parametrize(
    ("orth", "base", "ctag"),
    [
        # Agglutinative morphs (aglt)
        ("m", "być", "aglt:sg:pri:imperf:nwok"),
        ("ś", "być", "aglt:sg:sec:imperf:nwok"),
        ("em", "być", "aglt:sg:pri:imperf:wok"),
        ("eś", "być", "aglt:sg:sec:imperf:wok"),
        ("śmy", "być", "aglt:pl:pri:imperf:nwok"),
        ("ście", "być", "aglt:pl:sec:imperf:nwok"),
        # Bound words (burk)
        ("wraz", "wraz", "burk"),
        ("mimo", "mimo", "burk"),
        ("zamian", "zamian", "burk"),
        ("dala", "dala", "burk"),
        ("siak", "siak", "burk"),
        ("propos", "propos", "burk"),
        ("polelum", "polelum", "burk"),
        ("friko", "friko", "burk"),
        # Pre-adjectival adjectives (adja)
        ("czarno", "czarny", "adja"),
        ("biało", "biały", "adja"),
        ("polsko", "polski", "adja"),
        ("litowo", "litowy", "adja"),
        ("oszczędnościowo", "oszczędnościowy", "adja"),
        # Single-letter functional words
        ("w", "w", "prep:loc:nwok"),
        ("z", "z", "prep:gen:nwok"),
        ("o", "o", "prep:loc"),
        ("u", "u", "prep:gen"),
        ("i", "i", "conj"),
        ("a", "a", "conj"),
        ("i", "i", "qub"),
        ("a", "a", "qub"),
        ("z", "z", "qub"),
        ("a", "a", "comp"),
        ("o", "o", "interj"),
        ("a", "a", "interj"),
        # Pronouns / demonstratives overlapping Roman numerals
        ("mi", "ja", "ppron12:sg:dat:m1:pri:nakc"),
        ("ci", "ty", "ppron12:sg:dat:m1:sec:nakc"),
        ("ci", "ten", "adj:pl:nom:m1:pos"),
        # Real inflections adding Polish diacritics (must NOT drop!)
        ("ręką", "ręka", "subst:sg:inst:f"),
        ("szkołą", "szkoła", "subst:sg:inst:f"),
        ("drogą", "droga", "subst:sg:inst:f"),
        # Colloquial / valid inflected words
        ("streama", "stream", "subst:sg:gen:m3"),
        ("wywalić", "wywalić", "inf:perf"),
        ("antyperspirant", "antyperspirant", "subst:sg:nom:m3"),
        ("hejka", "hejka", "interj"),
        ("siema", "siema", "interj"),
    ],
)
def test_ccpl_protected_tokens_stay_active(
    orth: str, base: str, ctag: str
) -> None:
    """Protected morphs, function words, and valid forms pass."""
    assert ccpl_deferral_hit(ccpl_token_row(orth, base, ctag)) == ("", ())


def test_ccpl_sentence_contexts() -> None:
    """Sequence context flags hashtag and blank-head neighbors only."""
    rows = [
        ccpl_token_row("#", "#", "interp", ns=True),
        ccpl_token_row("trend", "trend", "subst:sg:nom:m3"),
        ccpl_token_row("Wi", "wi", "subst:sg:nom:m3", ns=True),
        ccpl_token_row("-Fi", "-Fi", "blank"),
        ccpl_token_row("kot", "kot", "subst:sg:nom:m2"),
    ]
    ctxs = ccpl_sentence_contexts(rows)
    assert [c.prev_is_hash_ns for c in ctxs] == [
        False,
        True,
        False,
        False,
        False,
    ]
    assert [c.next_is_blank for c in ctxs] == [
        False,
        False,
        True,
        False,
        False,
    ]


def test_ccpl_export_preserves_all_rows_and_stage00c(
    tmp_path: Path,
) -> None:
    """Export routes rejected CCPL tokens to deferred with 0 loss."""
    sources = tmp_path / "sources"
    write_manifest(sources, "ccpl")

    def lex(base: str, ctag: str) -> dict[str, Any]:
        """Build a lex element with the given base and ctag."""
        return {
            "tag": "lex",
            "attributes": {"disamb": "1"},
            "children": [
                {"tag": "base", "text": base},
                {"tag": "ctag", "text": ctag},
            ],
        }

    sentence = {
        "tag": "sentence",
        "children": [
            {
                "tag": "tok",
                "children": [
                    {"tag": "orth", "text": "m"},
                    lex("być", "aglt:sg:pri:imperf:nwok"),
                ],
            },
            {
                "tag": "tok",
                "children": [{"tag": "orth", "text": "#"}, lex("#", "interp")],
            },
            {"tag": "ns"},
            {
                "tag": "tok",
                "children": [
                    {"tag": "orth", "text": "kot"},
                    lex("kot", "subst:sg:nom:m2"),
                ],
            },
            {
                "tag": "tok",
                "children": [
                    {"tag": "orth", "text": "Wi"},
                    lex("wi", "subst:sg:nom:m3"),
                ],
            },
            {"tag": "ns"},
            {
                "tag": "tok",
                "children": [
                    {"tag": "orth", "text": "-Fi"},
                    lex("-Fi", "blank"),
                ],
            },
            {
                "tag": "tok",
                "children": [
                    {"tag": "orth", "text": "mi"},
                    lex("ja", "ppron12:sg:dat:m1:pri:nakc"),
                ],
            },
            {
                "tag": "tok",
                "children": [
                    {"tag": "orth", "text": "Ala"},
                    lex("Ala", "subst:sg:nom:f"),
                    lex("ala", "xxx"),
                ],
            },
            {
                "tag": "tok",
                "children": [
                    {"tag": "orth", "text": "byłem"},
                    lex("być", "praet:sg:m1:imperf"),
                ],
            },
        ],
    }
    write_raw_jsonl(
        tmp_path / "raw",
        "ccpl",
        "s.xml",
        [
            {
                "member": "s/1.ann.xml",
                "layer": "ccl",
                "node_path": "0/0/0",
                "tag": "sentence",
                "id": "s1",
                "record": sentence,
                "dataset": "ccpl",
            }
        ],
        json_columns=["record"],
    )
    out = tmp_path / "00b"
    res = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("ccpl",),
        )
    )
    # Active: m, mi, byłem (3); deferred: #, kot, Wi, -Fi, Ala (5).
    expected_active = 3
    expected_deferred = 5
    assert res.records == expected_active
    assert res.deferred == expected_deferred
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    d_lines = (
        (out / "deferred" / "ccpl" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    d_hdr = d_lines[0].split("\t")
    deferred = [
        dict(zip(d_hdr, ln.split("\t"), strict=True)) for ln in d_lines[1:]
    ]
    reasons = [r[DEFER_REASON_COLUMN] for r in deferred]
    assert reasons == [
        "ccpl_interp",
        "ccpl_hashtag_token",
        "ccpl_truncated_blank_head",
        "ccpl_blank",
        MULTI_ELEMENT_REASON,
    ]
    assert all(r[DEFER_COLUMNS_COLUMN] for r in deferred)
    assert SPARSE_COLUMN_REASON not in reasons

    scratch = tmp_path / "scratch"
    scratch.mkdir()
    words_path = RawSource(
        out, "ccpl", summary["tables"]["ccpl"]
    ).extract_words(scratch)
    w_hdr, *w_lines = words_path.read_text("utf-8").splitlines()
    w_rows = [
        dict(zip(w_hdr.split("\t"), ln.split("\t"), strict=True))
        for ln in w_lines
    ]
    assert [r["word"] for r in w_rows] == ["m", "mi", "byłem"]


def test_cleanup_regex_groups_keep_results() -> None:
    """Match/sub results of the regexes stay unchanged."""
    assert CTAG_RE.match("abc") is not None
    assert CTAG_RE.match("abc:sub") is not None
    assert CTAG_RE.match("Abc") is None
    assert REPEATED_RE.search("aaa") is not None
    assert REPEATED_RE.search("zaaaaz") is not None
    assert REPEATED_RE.search("aab") is None
    assert REPEATED_RE.sub(r"[\1]", "zaaaaz") == "z[a]z"
