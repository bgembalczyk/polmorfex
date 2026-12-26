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
from polmorfex.pipeline.word_extraction import Record
from polmorfex.source_modules.ccpl.table import (
    TOKEN_ROWS,
    split_record,
)
from tests.test_helpers import (
    NKJP_COLUMNS,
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


def test_export_writes_a_row_for_each_nkjp1m_token(tmp_path: Path) -> None:
    """Only the first token of each sentence is marked."""
    directory, tables = export_nkjp(tmp_path)
    entry = tables["nkjp1m"]["records"]
    lines = (directory / entry["path"]).read_text("utf-8").splitlines()
    assert lines[0].split("\t") == [
        SENTENCE_START_COLUMN,
        "lemmas",
        "nps",
        "tags",
        "tokens",
    ]
    assert [line.split("\t")[0] for line in lines[1:]] == ["1", "", "1"]
    assert entry["rows"] == len(lines) - 1
    assert entry["token_rows"]["columns"] == NKJP_COLUMNS


def test_the_reader_gives_a_record_for_each_row_of_tokens(
    tmp_path: Path,
) -> None:
    """Rows are not put back together; the number is the sentence."""
    directory, tables = export_nkjp(tmp_path)
    entry = tables["nkjp1m"]["records"]
    records = list(
        Record.read(directory / entry["path"], "nkjp1m", "records", entry)
    )
    assert [r.number for r in records] == [1, 1, 2]
    assert [r.cells["tokens"] for r in records] == [
        '"Kot"',
        '"śpi"',
        '"Pies"',
    ]
    assert [r.cells["nps"] for r in records] == ["false", "true", "false"]


def test_each_token_of_nkjp1m_is_read_with_its_cells(
    tmp_path: Path,
) -> None:
    """Each token has its own cells, sentence and place in it."""
    directory, tables = export_nkjp(tmp_path)
    records = list(RawSource(directory, "nkjp1m", tables).records("records"))
    assert [(r.number, r.cells["token_index"]) for r in records] == [
        (1, "1"),
        (1, "2"),
        (2, "1"),
    ]
    assert [r.cells["lemmas"] for r in records] == [
        '"kot"',
        '"spać"',
        '"pies"',
    ]


def test_nkjp1m_unquoted_escaping_round_trip(tmp_path: Path) -> None:
    """Quotes and backslashes round-trip cleanly in NKJP1M."""
    sentences = [
        {
            "cposes": ["Punct", "X", "N"],
            "lemmas": ['"', "\\", 'a"b\\c'],
            "nps": [False, True, False],
            "poses": ["interp", "xxx", "subst"],
            "tags": ["interp", "xxx", "subst:sg:nom:m1"],
            "tokens": ['"', "\\", 'a"b\\c'],
            "split": "train",
            "dataset": "nkjp1m",
        }
    ]
    directory, tables = export_nkjp(tmp_path, sentences)
    records = list(RawSource(directory, "nkjp1m", tables).records("records"))
    quoted = ['"\\""', '"\\\\"', '"a\\"b\\\\c"']
    assert [r.cells["tokens"] for r in records] == quoted
    assert [r.cells["lemmas"] for r in records] == quoted
    assert [r.cells["poses"] for r in records] == [
        '"interp"',
        '"xxx"',
        '"subst"',
    ]
    assert [r.cells["cposes"] for r in records] == ['"Punct"', '"X"', '"N"']
    assert [r.cells["nps"] for r in records] == ["false", "true", "false"]


def test_ccpl_tokens_are_read_back_from_the_rows_of_tokens(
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
    back = list(RawSource(directory, "ccpl", tables).records("records"))
    assert [json.loads(r.cells["orth"]) for r in back] == ["a", "kot", "i"]
    assert "parse_error" not in back[-1].cells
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


def test_nkjp1m_lemmas_are_left_out_deferred_and_read_back(
    tmp_path: Path,
) -> None:
    """A lemma equal to the token is empty, a broken one deferred."""
    words = [
        # token, lemma, tag
        ("Kot", "kot", "subst:sg:nom:m2"),
        ("i", "i", "conj"),
        ("em", "em", "aglt:sg:pri:imperf:wok"),
        ("śmy", "być", "aglt:pl:pri:imperf:nwok"),
        ("ż", "+ż", "qub"),
        ("+", "+", "interp"),
        ("--", "-", "interp"),
        (":", ":", "interp"),
        ("http://a.pl", "http://a.pl", "subst:sg:nom:n"),
        ("_", "_", "interp"),
        ("pro\xadszył", "proszyć", "praet:sg:m1:imperf"),
    ]
    tokens, lemmas, tags = (
        list(column) for column in zip(*words, strict=True)
    )
    sentence_row = {
        "cposes": ["X"] * len(words),
        "lemmas": lemmas,
        "nps": [False] * len(words),
        "poses": [tag.partition(":")[0] for tag in tags],
        "tags": tags,
        "tokens": tokens,
        "split": "train",
        "dataset": "nkjp1m",
    }
    directory, tables = export_nkjp(tmp_path, [sentence_row, sentence_row])
    entry = tables["nkjp1m"]["records"]
    lines = (directory / entry["path"]).read_text("utf-8").splitlines()
    stored = [line.split("\t")[1] for line in lines[1 : len(words) + 1]]
    assert stored == [
        "kot",
        "",
        "_",
        "być",
        "_",
        "",
        "-",
        "",
        "",
        "",
        "proszyć",
    ]
    assert lines[1].split("\t")[3] != '"subst:sg:nom:m2"'
    deferred = entry["deferred_items"]
    assert deferred["reasons"] == {
        "affix_notation_lemma": 2,
        "wrong_agglutinate_lemma": 2,
    }
    records = list(
        Record.read(directory / entry["path"], "nkjp1m", "records", entry)
    )
    assert [r.number for r in records] == [1] * len(words) + [2] * len(words)
    assert [r.cells["token_index"] for r in records[: len(words)]] == [
        str(n) for n in range(1, len(words) + 1)
    ]
    read = [json.loads(r.cells["lemmas"]) for r in records[: len(words)]]
    assert read == [
        "" if token in {"em", "ż"} else lemma for token, lemma, _ in words
    ]
    assert json.loads(records[len(words) - 1].cells["tokens"]) == "proszył"
    assert json.loads(records[0].cells["tags"]) == "subst:sg:nom:m2"
