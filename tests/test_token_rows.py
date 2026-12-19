"""Tests for the rows of tokens in the Stage 00b tables."""

import json
from typing import TYPE_CHECKING, Any

import pytest
import yaml

from polmorfex.pipeline.ccpl_table import (
    SENTENCE_COLUMNS,
    TOKEN_ROWS,
    split_record,
)
from polmorfex.pipeline.lifted_tables import join_cells
from polmorfex.pipeline.source_words import (
    TOKEN_ROWS as SOURCE_TOKEN_ROWS,
)
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.token_rows import INDEX, RECORD, TokenRows
from polmorfex.pipeline.word_extraction import read_raw_records
from tests.test_base_lemmas_and_relations import write_manifest

if TYPE_CHECKING:
    from pathlib import Path

NKJP_COLUMNS = ["cposes", "lemmas", "nps", "poses", "tags", "tokens"]


def token(text: str) -> dict[str, Any]:
    """Return a CCPL token with the form ``text``."""
    return {
        "tag": "tok",
        "text": "\n ",
        "tail": "\n",
        "children": [{"tag": "orth", "text": text}],
    }


def ccpl_record(children: list[dict[str, Any]]) -> dict[str, str]:
    """Return a Stage 00a CCPL row of a sentence with ``children``."""
    record = {"tag": "chunk", "attributes": {"id": "s1"}, "children": children}
    return {"id": "s1", "record": json.dumps(record), "dataset": "ccpl"}


def sentence(children: list[dict[str, Any]]) -> dict[str, str]:
    """Return the cells of the sentence of CCPL ``children``."""
    return split_record(ccpl_record(children))


def test_ccpl_tokens_have_a_row_each_with_their_space_flag() -> None:
    """``ns`` after the first token marks only that token."""
    cells = sentence([token("a"), {"tag": "ns"}, token("b")])
    rows = TOKEN_ROWS.explode(cells, 7)
    assert [(r[RECORD], r[INDEX], r["ns"]) for r in rows] == [
        ("7", "1", "true"),
        ("7", "2", "false"),
    ]
    assert [r["tok.tag"] for r in rows] == ['"tok"', '"tok"']
    assert {r["id"] for r in rows} == {"s1"}
    assert {r["dataset"] for r in rows} == {"ccpl"}
    assert all(r["lex"] == r["chunk"] == "" for r in rows)
    assert TOKEN_ROWS.regroup(rows) == cells


def test_ccpl_cells_of_the_sentence_get_a_row_of_their_own() -> None:
    """A sentence-level ``lex`` is in a row without a token number."""
    lex = {"tag": "lex", "children": [{"tag": "base", "text": "x"}]}
    cells = sentence([token("a"), lex])
    rows = TOKEN_ROWS.explode(cells, 1)
    assert [r[INDEX] for r in rows] == ["1", ""]
    assert rows[1]["lex"] == cells["lex"]
    assert rows[1]["tok.children"] == rows[1]["ns"] == ""
    assert TOKEN_ROWS.regroup(rows) == cells


def test_a_sentence_without_tokens_keeps_a_row() -> None:
    """Nothing is lost for an empty or a broken document."""
    for cells in (sentence([]), split_record(error_record())):
        rows = TOKEN_ROWS.explode(cells, 3)
        assert len(rows) == 1
        assert rows[0][INDEX] == ""
        assert TOKEN_ROWS.regroup(rows) == cells


def error_record() -> dict[str, str]:
    """Return a Stage 00a CCPL row of a document that did not parse."""
    record = {"parse_error": "mismatched tag", "raw_xml": "<orth>a</orth>"}
    return {"id": "", "record": json.dumps(record), "dataset": "ccpl"}


def test_rows_come_back_as_the_row_of_stage_00a() -> None:
    """Joining the lifted columns restores the original ``tok``."""
    cells = sentence([token("a"), {"tag": "ns"}, token("b")])
    back = TOKEN_ROWS.regroup(TOKEN_ROWS.explode(cells, 1))
    summary = {"list_columns": {"tok": ["tag", "text", "tail", "children"]}}
    names = ["id", "tok", "ns", "lex", "chunk", "parse_error", "raw_xml"]
    joined = join_cells(back, [*names, "dataset"], summary)
    tokens = json.loads(joined["tok"])
    assert [t["children"][0]["text"] for t in tokens] == ["a", "b"]
    assert json.loads(joined["ns"]) == [0]
    assert list(SENTENCE_COLUMNS) == [*names, "dataset"]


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
    cells = {**sentence([token("a"), token("b")]), "tok.tail": '["\\n"]'}
    with pytest.raises(ValueError, match="unequal"):
        TOKEN_ROWS.explode(cells, 1)


def test_rows_in_the_wrong_order_are_refused() -> None:
    """Token numbers must run from 1 without a gap."""
    rows = TOKEN_ROWS.explode(sentence([token("a"), token("b")]), 1)
    with pytest.raises(ValueError, match="out of order"):
        TOKEN_ROWS.regroup(rows[::-1])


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
    assert nkjp.columns_of(list(cells))[:2] == [RECORD, INDEX]
    assert [(r["tokens"], r["nps"], r["dataset"]) for r in rows] == [
        ('"Kot"', "false", "nkjp1m"),
        ('"śpi"', "true", "nkjp1m"),
    ]
    assert nkjp.regroup(rows) == cells


def test_the_summary_describes_the_rows() -> None:
    """A reader finds the layout of the rows in the table summary."""
    described = TOKEN_ROWS.describe()
    assert TokenRows.from_summary(described) == TokenRows(
        TOKEN_ROWS.columns, TOKEN_ROWS.positions
    )
    assert TokenRows.from_summary({}) is None


def write_nkjp(root: Path, sentences: list[dict[str, Any]]) -> None:
    """Write a Stage 00a export of NKJP1M, one file."""
    path = root / "nkjp1m" / "nkjp1m" / "records.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(json.dumps(row) + "\n" for row in sentences),
        encoding="utf-8",
    )
    columns = [*NKJP_COLUMNS, "split", "dataset"]
    table = {
        "path": path.relative_to(root).as_posix(),
        "columns": columns,
        "json_columns": NKJP_COLUMNS,
    }
    (root / "SUMMARY.yaml").write_text(
        yaml.safe_dump({"tables": {"nkjp1m": {"nkjp1m": {"records": table}}}}),
        encoding="utf-8",
    )


def test_export_writes_rows_of_tokens_and_reads_sentences(
    tmp_path: Path,
) -> None:
    """The table has a row for each token; the reader regroups them."""
    sentences = [
        {
            "cposes": ["N", "V"],
            "lemmas": ["kot", "spać"],
            "nps": [False, True],
            "poses": ["subst", "fin"],
            "tags": ["a", "b"],
            "tokens": ["Kot", "śpi"],
            "split": "train",
            "dataset": "nkjp1m",
        },
        {
            "cposes": ["N"],
            "lemmas": ["pies"],
            "nps": [False],
            "poses": ["subst"],
            "tags": ["a"],
            "tokens": ["Pies"],
            "split": "test",
            "dataset": "nkjp1m",
        },
    ]
    sources = tmp_path / "sources"
    write_manifest(sources / "lexical" / "nkjp1m", ["a.jsonl"], "git")
    write_nkjp(tmp_path / "raw", sentences)
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=tmp_path / "words",
            sources=("nkjp1m",),
        )
    )
    directory = result.summary_path.parent
    summary = yaml.safe_load((directory / "SUMMARY.yaml").read_text("utf-8"))
    entry = summary["tables"]["nkjp1m"]["nkjp1m"]["records"]
    table = directory / entry["path"]
    header, *lines = table.read_text(encoding="utf-8").splitlines()
    assert header.split("\t") == [RECORD, INDEX, *NKJP_COLUMNS, "dataset"]
    assert [line.split("\t")[:2] for line in lines] == [
        ["1", "1"],
        ["1", "2"],
        ["2", "1"],
    ]
    assert entry["rows"] == len(lines)
    assert entry["token_rows"]["columns"] == NKJP_COLUMNS
    records = list(read_raw_records(table, "nkjp1m", "records", entry))
    assert [r.number for r in records] == [1, 2]
    assert json.loads(records[0].cells["tokens"]) == ["Kot", "śpi"]
    assert json.loads(records[0].cells["nps"]) == [False, True]
    assert json.loads(records[1].cells["lemmas"]) == ["pies"]
