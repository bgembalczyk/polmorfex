"""Tests for the rows of tokens in the Stage 00b tables."""

import json
from typing import TYPE_CHECKING

import pytest

from polmorfex.pipeline.constants import (
    SENTENCE_START_COLUMN,
    TOKEN_INDEX_COLUMN,
    TOKEN_RECORD_COLUMN,
)
from polmorfex.pipeline.source_words import (
    TOKEN_ROWS as SOURCE_TOKEN_ROWS,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.pipeline.token_rows import TokenRows
from polmorfex.source_modules.ccpl.table import (
    TOKEN_ROWS,
    split_record,
)
from tests.helpers import (
    ccpl_record,
    error_record,
    export_nkjp,
    load_yaml_mapping,
    sentence,
    token,
    token_node,
    write_ccpl,
    write_manifest,
)

if TYPE_CHECKING:
    from pathlib import Path
    from typing import Any


def test_ccpl_tokens_have_a_row_each_with_their_space_flag() -> None:
    """``ns`` after the first token marks only that token."""
    cells = sentence([token("a"), {"tag": "ns"}, token("b")])
    rows = TOKEN_ROWS.explode(cells, 7)
    assert [r["ns"] for r in rows] == ["true", "false"]
    assert all(
        TOKEN_RECORD_COLUMN not in r and TOKEN_INDEX_COLUMN not in r
        for r in rows
    )
    assert [r["orth"] for r in rows] == ['"a"', '"b"']
    assert [r["lex.base"] for r in rows] == ["[]", "[]"]
    assert all("id" not in r for r in rows)
    assert {r["dataset"] for r in rows} == {"ccpl"}


def test_an_empty_chunk_is_dropped_and_one_with_tokens_refused() -> None:
    """Nothing is lost with the chunks: they have no content here."""
    empty = {"tag": "chunk", "attributes": {"id": "c", "type": ""}}
    assert "chunk" not in sentence([token("a"), empty])
    chunk = {"tag": "chunk", "children": [token("x")]}
    with pytest.raises(ValueError, match="outside the columns"):
        sentence([token("a"), chunk])


def test_a_sentence_without_tokens_has_no_row() -> None:
    """It has no cell of its own either, so nothing is lost."""
    assert TOKEN_ROWS.explode(sentence([]), 3) == []
    assert TOKEN_ROWS.explode(split_record(error_record()), 3) != []


@pytest.mark.parametrize(
    "ns",
    ["[-1]", "[0,0]", "[1]", "[true]"],
)
def test_marks_that_cannot_come_back_are_refused(ns: str) -> None:
    """An ``ns`` before the first token or twice cannot be a flag."""
    cells = {**sentence([token("a")]), "ns": ns}
    with pytest.raises(ValueError, match="token rows"):
        TOKEN_ROWS.explode(cells, 1)


def test_lists_of_unequal_length_are_refused() -> None:
    """Parallel lists must have one element for each token."""
    cells = {**sentence([token("a"), token("b")]), "orth": '["a"]'}
    with pytest.raises(ValueError, match="unequal"):
        TOKEN_ROWS.explode(cells, 1)


def test_nkjp1m_tokens_are_scalars_of_their_columns() -> None:
    """Each token has its form, lemma and tags in one JSON value."""
    nkjp = SOURCE_TOKEN_ROWS["nkjp1m"]
    cells = {
        "cposes": '["N","V"]',
        "lemmas": '["kot","spać"]',
        "nps": "[false,true]",
        "poses": '["subst","fin"]',
        "tags": '["subst:sg","fin:sg"]',
        "tokens": '["Kot","śpi"]',
        "dataset": "nkjp1m",
    }
    rows = nkjp.explode(cells, 5)
    assert nkjp.columns_of(list(cells))[0] == SENTENCE_START_COLUMN
    assert [r[SENTENCE_START_COLUMN] for r in rows] == ["1", ""]
    with pytest.raises(ValueError, match="no tokens"):
        nkjp.explode(dict.fromkeys(cells, ""), 2)
    assert [(r["tokens"], r["nps"], r["dataset"]) for r in rows] == [
        ('"Kot"', "false", "nkjp1m"),
        ('"śpi"', "true", "nkjp1m"),
    ]


def test_the_summary_describes_the_rows() -> None:
    """A reader finds the layout of the rows in the table summary."""
    described = TOKEN_ROWS.describe()
    assert TokenRows.from_summary(described) == TokenRows(
        TOKEN_ROWS.columns, TOKEN_ROWS.positions, numbered=False
    )
    assert described["token_rows"]["numbered"] is False
    assert TokenRows.from_summary({}) is None


def _sentence(*words: tuple[str, str, str, bool]) -> dict[str, Any]:
    """Return a sentence of ``(token, lemma, tag, no space)`` words."""
    tokens, lemmas, tags, nps = (
        list(column) for column in zip(*words, strict=True)
    )
    return {
        "cposes": ["X"] * len(words),
        "lemmas": lemmas,
        "nps": nps,
        "poses": [tag.partition(":")[0] for tag in tags],
        "tags": tags,
        "tokens": tokens,
        "split": "train",
        "dataset": "nkjp1m",
    }


# Token, lemma, tag, no space before and the reason of the deferral.
WORDS = [
    ("Kot", "kot", "subst:sg:nom:m2", False, "sentence_start_token"),
    ("i", "i", "conj", False, ""),
    ("koty", "kot", "subst:pl:nom:m2", False, "lemma_other_than_token"),
    ("em", "em", "aglt:sg:pri:imperf:wok", True, "wrong_agglutinate_lemma"),
    ("śmy", "być", "aglt:pl:pri:imperf:nwok", True, "lemma_other_than_token"),
    ("ż", "+ż", "qub", True, "affix_notation_lemma"),
    ("+", "+", "interp", False, ""),
    (".", ".", "interp", True, "no_space_before"),
    ("_", "_", "interp", False, ""),
    ("pro\xadszył", "proszył", "praet:sg:m1:imperf", False, ""),
]


def test_listed_nkjp1m_tokens_are_deferred_with_their_numbers(
    tmp_path: Path,
) -> None:
    """A deferred token keeps its cells; both tables make the source."""
    sentence = _sentence(*(word[:4] for word in WORDS))
    directory, tables = export_nkjp(tmp_path, [sentence, sentence])
    entry = tables["nkjp1m"]["records"]
    lines = (directory / entry["path"]).read_text("utf-8").splitlines()
    assert lines[0].split("\t") == ["tags", "tokens"]
    assert entry["dropped_columns"] == {
        "sentence_start": "",
        "lemmas": "",
        "nps": "",
    }
    kept = [word for word in WORDS if not word[4]] * 2
    tokens = [line.split("\t")[1] for line in lines[1:]]
    assert tokens == ["i", "+", "_", "proszył"] * 2
    deferred = entry["deferred_file"]
    assert deferred["reasons"] == dict.fromkeys(
        sorted(word[4] for word in WORDS if word[4]), 2
    ) | {"lemma_other_than_token": 4}
    path = directory / deferred["path"]
    header, *rows = (
        line.split("\t") for line in path.read_text("utf-8").splitlines()
    )
    found = [dict(zip(header, row, strict=True)) for row in rows]
    size = len(WORDS)
    assert [(int(row["token_row"]), row["defer_reason"]) for row in found] == [
        (start + position, word[4])
        for start in (1, size + 1)
        for position, word in enumerate(WORDS)
        if word[4]
    ]
    starts = [row["token_row"] for row in found if row["sentence_start"]]
    assert starts == ["1", str(size + 1)]
    records = list(RawSource(directory, "nkjp1m", tables).records("records"))
    assert [r.number for r in records] == list(range(1, len(kept) + 1))
    read = [json.loads(r.cells["tokens"]) for r in records]
    assert read == tokens
    assert [json.loads(r.cells["lemmas"]) for r in records] == tokens
    assert [r.cells["nps"] for r in records] == ["false"] * len(kept)
    assert [r.cells["sentence_start"] for r in records] == [""] * len(kept)
    assert "sentence" not in records[0].cells
    assert [r.cells["cposes"] for r in records] == ['"X"'] * len(kept)
    assert json.loads(records[0].cells["poses"]) == "conj"


def test_nkjp1m_unquoted_escaping_round_trip(tmp_path: Path) -> None:
    """Quotes and backslashes round-trip cleanly in NKJP1M."""
    # The first word starts the sentence, so it is deferred.
    words = ["a", '"', "\\", 'a"b\\c']
    sentence = _sentence(*((w, w, "interp", False) for w in words))
    directory, tables = export_nkjp(tmp_path, [sentence])
    records = list(RawSource(directory, "nkjp1m", tables).records("records"))
    quoted = ['"\\""', '"\\\\"', '"a\\"b\\\\c"']
    assert [r.cells["tokens"] for r in records] == quoted
    assert [r.cells["lemmas"] for r in records] == quoted


def test_ccpl_words_are_found_from_the_rows_of_tokens(
    tmp_path: Path,
) -> None:
    """Valid CCPL tokens stay active; broken XML tokens defer."""
    records = [
        {
            **ccpl_record(
                [
                    token_node("a", "a", "conj"),
                    {"tag": "ns"},
                    token_node("kot", "kot", "subst:sg:nom:m2"),
                ]
            )
        },
        {**ccpl_record([token_node("i", "i", "conj")]), "id": "s2"},
        {
            "id": "s3",
            "record": json.dumps(
                {
                    "parse_error": "bad",
                    "raw_xml": "<tok><orth>c</orth></tok>"
                    "<tok><orth>d</orth></tok>",
                }
            ),
            "dataset": "ccpl",
        },
    ]
    rows = [
        {
            "member": "m",
            "layer": "l",
            "node_path": "p",
            "tag": "t",
            **r,
            "record": json.loads(r["record"]),
        }
        for r in records
    ]
    sources = tmp_path / "sources"
    write_manifest(sources / "lexical" / "ccpl", ["ccpl.zip"], "git")
    write_ccpl(tmp_path / "raw", rows)
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=tmp_path / "words",
            sources=("ccpl",),
        )
    )
    directory = result.summary_path.parent
    summary = load_yaml_mapping(
        (directory / "SUMMARY.yaml").read_text("utf-8")
    )
    tables = summary["tables"]["ccpl"]
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    table = RawSource(directory, "ccpl", tables).extract_words(scratch)
    header, *lines = table.read_text(encoding="utf-8").splitlines()
    found = [
        dict(zip(header.split("\t"), line.split("\t"), strict=True))
        for line in lines
    ]
    assert [r["word"] for r in found] == ["a", "kot", "i"]
    assert "parse_error" not in found[-1]
    expected_deferred = 2
    assert result.deferred == expected_deferred


def test_a_lex_under_the_sentence_is_accepted_and_not_kept() -> None:
    """Nothing reads the analyses outside the tokens."""
    lex = {
        "tag": "lex",
        "attributes": {"disamb": "1"},
        "children": [
            {"tag": "base", "text": "S"},
            {"tag": "ctag", "text": "brev:pun"},
        ],
    }
    cells = sentence([token("a"), lex])
    assert json.loads(cells["orth"]) == ["a"]
    assert "lex" not in cells
