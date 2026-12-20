"""Tests for merging the tokens of a verb form in the CCPL table."""

import json
from typing import Any

import pytest

from polmorfex.pipeline.ccpl_table import (
    TOKEN_ROWS,
    build_token,
    split_record,
)
from polmorfex.pipeline.normalized_words.adapters import ccpl

PRAET = "praet:sg:f:perf"
AGLT = "aglt:sg:pri:imperf:nwok"
Token = tuple[str, str, str]
JSON_COLUMNS = {*TOKEN_ROWS.columns, *TOKEN_ROWS.positions}


def token_node(form: str, base: str, ctag: str) -> dict[str, Any]:
    """Return the JSON of a ``tok`` with one analysis."""
    return {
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


def sentence(tokens: list[Token], joined: set[int]) -> dict[str, str]:
    """Return a sentence with an ``ns`` after the tokens ``joined``."""
    children: list[dict[str, Any]] = []
    for number, (form, base, ctag) in enumerate(tokens):
        children.append(token_node(form, base, ctag))
        if number in joined:
            children.append({"tag": "ns"})
    record = {
        "tag": "sentence",
        "attributes": {"id": "s1"},
        "children": children,
    }
    return {"id": "s1", "record": json.dumps(record), "dataset": "ccpl"}


def merge(tokens: list[Token], joined: set[int]) -> list[dict[str, Any]]:
    """Return the rows of tokens of the sentence, decoded."""
    row = split_record(sentence(tokens, joined))
    rows = TOKEN_ROWS.explode(row, 1)
    return [
        {
            name: json.loads(value) if name in JSON_COLUMNS else value
            for name, value in token.items()
        }
        for token in rows
    ]


def forms(rows: list[dict[str, Any]]) -> list[str]:
    """Return the forms of the rows."""
    return [row["orth"] for row in rows]


def test_praet_and_agglutinant_make_one_form() -> None:
    """``kupiła`` and ``m`` are ``kupiłam`` with an SGJP tag."""
    rows = merge([("kupiła", "kupić", PRAET), ("m", "być", AGLT)], joined={0})
    assert len(rows) == 1
    row = rows[0]
    assert row["orth"] == "kupiłam"
    assert row["lex.base"] == ["kupić"]
    assert row["lex.ctag"] == ["praet:sg:f:pri:perf"]
    assert row["ns"] is False
    assert row["segments"] == [
        {
            "orth": "kupiła",
            "lex.base": ["kupić"],
            "lex.ctag": [PRAET],
            "ns": True,
        },
        {
            "orth": "m",
            "lex.base": ["być"],
            "lex.ctag": [AGLT],
            "ns": False,
        },
    ]


def test_praet_and_particle_make_a_conditional_in_third_person() -> None:
    """``chciał`` and ``by`` are ``chciałby``, with person ``ter``."""
    rows = merge(
        [
            ("chciał", "chcieć", "praet:sg:m1:imperf"),
            ("by", "by", "qub"),
        ],
        joined={0},
    )
    assert forms(rows) == ["chciałby"]
    assert rows[0]["lex.ctag"] == ["cond:sg:m1:ter:imperf"]
    assert rows[0]["lex.base"] == ["chcieć"]
    assert [s["orth"] for s in rows[0]["segments"]] == ["chciał", "by"]


def test_praet_particle_and_agglutinant_make_one_form() -> None:
    """The longest group wins: ``chciał`` + ``by`` + ``m``."""
    rows = merge(
        [
            ("chciał", "chcieć", "praet:sg:m1:imperf"),
            ("by", "by", "qub"),
            ("m", "być", AGLT),
            ("tego", "to", "subst:sg:gen:n"),
        ],
        joined={0, 1},
    )
    assert forms(rows) == ["chciałbym", "tego"]
    assert rows[0]["lex.ctag"] == ["cond:sg:m1:pri:imperf"]
    assert [s["ns"] for s in rows[0]["segments"]] == [True, True, False]
    assert rows[1]["segments"] == []


def test_ns_of_the_last_segment_is_kept() -> None:
    """``ns`` follows the merged token."""
    tokens = [
        ("Wczoraj", "wczoraj", "adv"),
        ("kupiła", "kupić", PRAET),
        ("m", "być", AGLT),
        (",", ",", "interp"),
        ("ale", "ale", "conj"),
    ]
    rows = merge(tokens, joined={1, 2})
    assert forms(rows) == ["Wczoraj", "kupiłam", ",", "ale"]
    assert [row["ns"] for row in rows] == [False, True, False, False]
    assert rows[1]["segments"][0]["ns"] is True


def test_ns_before_the_first_token_stays_before_it() -> None:
    """The position -1 is not moved by a merge."""
    row = split_record(
        {
            "id": "s1",
            "dataset": "ccpl",
            "record": json.dumps(
                {
                    "tag": "sentence",
                    "children": [
                        {"tag": "ns"},
                        token_node("kupiła", "kupić", PRAET),
                        {"tag": "ns"},
                        token_node("m", "być", AGLT),
                    ],
                }
            ),
        }
    )
    assert json.loads(row["ns"]) == [-1]
    assert json.loads(row["orth"]) == ["kupiłam"]


def test_two_groups_next_to_each_other_are_both_merged() -> None:
    """A merge does not hide the group that follows it."""
    tokens = [
        ("kupiła", "kupić", PRAET),
        ("m", "być", AGLT),
        ("chciał", "chcieć", "praet:sg:m1:imperf"),
        ("by", "by", "qub"),
    ]
    rows = merge(tokens, joined={0, 2})
    assert forms(rows) == ["kupiłam", "chciałby"]


def test_marks_of_the_stem_are_ignored_in_the_new_tag() -> None:
    """``agl`` and ``nagl`` are not part of the SGJP tag."""
    rows = merge(
        [
            ("mogł", "móc", "praet:sg:m1:imperf:agl"),
            ("em", "być", "aglt:sg:pri:imperf:wok"),
        ],
        joined={0},
    )
    assert rows[0]["lex.ctag"] == ["praet:sg:m1:pri:imperf"]
    rows = merge(
        [
            ("mógł", "móc", "praet:sg:m1:imperf:nagl"),
            ("by", "by", "qub"),
        ],
        joined={0},
    )
    assert rows[0]["lex.ctag"] == ["cond:sg:m1:ter:imperf"]


def test_upper_case_agglutinant_is_merged() -> None:
    """The form of the agglutinant is compared without its case."""
    rows = merge([("KUPIŁA", "kupić", PRAET), ("M", "być", AGLT)], joined={0})
    assert forms(rows) == ["KUPIŁAM"]


def test_repeated_identical_analyses_count_as_one() -> None:
    """A token with the same analysis twice is not ambiguous."""
    twice = token_node("kupiła", "kupić", PRAET)
    twice["children"].append(twice["children"][1])
    record = {
        "tag": "sentence",
        "children": [
            twice,
            {"tag": "ns"},
            token_node("m", "być", AGLT),
        ],
    }
    row = split_record(
        {"id": "s1", "record": json.dumps(record), "dataset": "ccpl"}
    )
    assert json.loads(row["orth"]) == ["kupiłam"]
    assert json.loads(row["segments"])[0][0]["lex.base"] == [
        "kupić",
        "kupić",
    ]


UNCHANGED: list[tuple[str, list[Token], set[int]]] = [
    (
        "the number of the verb and the agglutinant differ",
        [("kupili", "kupić", "praet:pl:m1:perf"), ("m", "być", AGLT)],
        {0},
    ),
    (
        "a space follows the verb",
        [("kupiła", "kupić", PRAET), ("m", "być", AGLT)],
        set(),
    ),
    (
        "by is a complementizer",
        [("kupiła", "kupić", PRAET), ("by", "by", "comp")],
        {0},
    ),
    (
        "winien is not a praet",
        [("winien", "winien", "winien:sg:m1:imperf"), ("em", "być", AGLT)],
        {0},
    ),
    (
        "the tag of the verb is bare",
        [("kupiła", "kupić", "praet"), ("m", "być", AGLT)],
        {0},
    ),
    (
        "the agglutinant is not być",
        [("kupiła", "kupić", PRAET), ("m", "mieć", AGLT)],
        {0},
    ),
    (
        "the form of the agglutinant does not fit its tag",
        [
            ("kupiła", "kupić", PRAET),
            ("ś", "być", "aglt:sg:pri:imperf:nwok"),
        ],
        {0},
    ),
    (
        "the form is not an agglutinant",
        [("kupiła", "kupić", PRAET), ("x", "być", AGLT)],
        {0},
    ),
    (
        "the second token is not an agglutinant",
        [("kupiła", "kupić", PRAET), ("dom", "dom", "subst:sg:nom:m3")],
        {0},
    ),
    (
        "the particle is followed by an agglutinant that disagrees",
        [
            ("chciał", "chcieć", "praet:sg:m1:imperf"),
            ("by", "by", "qub"),
            ("śmy", "być", "aglt:pl:pri:imperf:nwok"),
        ],
        {0, 1},
    ),
    (
        "the verb is the last token",
        [("m", "być", AGLT), ("kupiła", "kupić", PRAET)],
        {1},
    ),
]


@pytest.mark.parametrize(
    ("tokens", "joined"),
    [pytest.param(t, j, id=name) for name, t, j in UNCHANGED],
)
def test_tokens_that_do_not_fit_stay_as_they_were(
    tokens: list[Token], joined: set[int]
) -> None:
    """Every token keeps its row, and has no segments."""
    rows = merge(tokens, joined)
    assert forms(rows) == [form for form, _, _ in tokens]
    assert [row["lex.ctag"] for row in rows] == [[c] for _, _, c in tokens]
    assert all(row["segments"] == [] for row in rows)


def test_agglutinant_after_a_space_is_left_out_of_the_conditional() -> None:
    """Only ``chciałby`` is merged if a space follows ``by``."""
    rows = merge(
        [
            ("chciał", "chcieć", "praet:sg:m1:imperf"),
            ("by", "by", "qub"),
            ("m", "być", AGLT),
        ],
        joined={0},
    )
    assert forms(rows) == ["chciałby", "m"]


def test_ambiguous_analyses_are_not_merged() -> None:
    """A token with two different analyses is left alone."""
    ambiguous = token_node("kupiła", "kupić", PRAET)
    ambiguous["children"].append(
        token_node("x", "kupiła", "subst:sg:nom:f")["children"][1]
    )
    record = {
        "tag": "sentence",
        "children": [
            ambiguous,
            {"tag": "ns"},
            token_node("m", "być", AGLT),
        ],
    }
    row = split_record(
        {"id": "s1", "record": json.dumps(record), "dataset": "ccpl"}
    )
    assert json.loads(row["orth"]) == ["kupiła", "m"]
    assert json.loads(row["segments"]) == [[], []]


def test_stage_00c_gets_the_merged_form_with_its_lemma_and_tag() -> None:
    """The entry of the merged token is ``kupiłam``, ``kupić``."""
    rows = merge([("kupiła", "kupić", PRAET), ("m", "być", AGLT)], joined={0})
    cells = {
        name: json.dumps(value, ensure_ascii=False)
        for name, value in rows[0].items()
    }
    token = build_token(cells)
    assert [s["orth"] for s in token["segments"]] == ["kupiła", "m"]
    entries = list(
        ccpl(
            [
                {
                    "parse_error": "",
                    "token_record": json.dumps(token),
                    "ns": cells["ns"],
                }
            ]
        )
    )
    entry = entries[0][0]
    assert [(p.text, p.start, p.end) for p in entry.parts] == [
        ("kupiła", 0, 6),
        ("m", 6, 7),
    ]
    assert [p.analyses[0].lemma for p in entry.parts] == ["kupić", "być"]
    assert entry.parts[1].analyses[0].tag == AGLT
    assert (entry.form, entry.lemma, entry.pos) == (
        "kupiłam",
        "kupić",
        "praet:sg:f:pri:perf",
    )
