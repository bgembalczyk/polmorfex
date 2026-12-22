"""Tests for the rows of tokens in the Stage 00b tables."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.core.io import dump_yaml, load_yaml
from polmorfex.pipeline.ccpl_table import (
    TOKEN_ROWS,
    split_record,
)
from polmorfex.pipeline.constants import (
    TOKEN_INDEX_COLUMN,
    TOKEN_RECORD_COLUMN,
)
from polmorfex.pipeline.source_words import (
    TOKEN_ROWS as SOURCE_TOKEN_ROWS,
)
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.token_rows import TokenRows
from polmorfex.pipeline.word_extraction import (
    RawSource,
    extract_words,
    read_raw_records,
)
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


def error_record() -> dict[str, str]:
    """Return a Stage 00a CCPL row of a document that did not parse."""
    record = {
        "parse_error": "mismatched tag",
        "raw_xml": "<tok><orth>a</orth></tok>",
    }
    return {"id": "", "record": json.dumps(record), "dataset": "ccpl"}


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
    assert nkjp.columns_of(list(cells))[:2] == [
        TOKEN_RECORD_COLUMN,
        TOKEN_INDEX_COLUMN,
    ]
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
        dump_yaml({"tables": {"nkjp1m": {"nkjp1m": {"records": table}}}}),
        encoding="utf-8",
    )


def export_nkjp(tmp_path: Path) -> tuple[Path, dict[str, Any]]:
    """Run Stage 00b over two NKJP1M sentences."""
    sentences = [
        {
            "cposes": ["N", "V"],
            "lemmas": ["kot", "spać"],
            "nps": [False, True],
            "poses": ["subst", "fin"],
            "tags": ["subst:sg:nom:m1", "fin:sg:ter:imperf"],
            "tokens": ["Kot", "śpi"],
            "split": "train",
            "dataset": "nkjp1m",
        },
        {
            "cposes": ["N"],
            "lemmas": ["pies"],
            "nps": [False],
            "poses": ["subst"],
            "tags": ["subst:sg:nom:m1"],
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
    summary = load_yaml((directory / "SUMMARY.yaml").read_text("utf-8"))
    return directory, summary["tables"]["nkjp1m"]


def test_export_writes_a_row_for_each_nkjp1m_token(tmp_path: Path) -> None:
    """The table has the sentence and token numbers first."""
    directory, tables = export_nkjp(tmp_path)
    entry = tables["nkjp1m"]["records"]
    lines = (directory / entry["path"]).read_text("utf-8").splitlines()
    assert lines[0].split("\t") == [
        TOKEN_RECORD_COLUMN,
        TOKEN_INDEX_COLUMN,
        "lemmas",
        "nps",
        "tags",
        "tokens",
    ]
    assert [line.split("\t")[:2] for line in lines[1:]] == [
        ["1", "1"],
        ["1", "2"],
        ["2", "1"],
    ]
    assert entry["rows"] == len(lines) - 1
    assert entry["token_rows"]["columns"] == NKJP_COLUMNS


def test_the_reader_gives_a_record_for_each_row_of_tokens(
    tmp_path: Path,
) -> None:
    """Rows are not put back together; the number is the sentence."""
    directory, tables = export_nkjp(tmp_path)
    entry = tables["nkjp1m"]["records"]
    records = list(
        read_raw_records(directory / entry["path"], "nkjp1m", "records", entry)
    )
    assert [r.number for r in records] == [1, 1, 2]
    assert [r.cells["tokens"] for r in records] == [
        '"Kot"',
        '"śpi"',
        '"Pies"',
    ]
    assert [r.cells["nps"] for r in records] == ["false", "true", "false"]


def extract(directory: Path, tables: dict[str, Any], tmp: Path) -> list[Any]:
    """Return the rows of the word table of the NKJP1M export."""
    scratch = tmp / "scratch"
    scratch.mkdir()
    table = extract_words(RawSource(directory, "nkjp1m", tables), scratch)
    header, *lines = table.read_text(encoding="utf-8").splitlines()
    return [
        dict(zip(header.split("\t"), line.split("\t"), strict=True))
        for line in lines
    ]


def test_words_of_nkjp1m_are_found_from_the_rows_of_tokens(
    tmp_path: Path,
) -> None:
    """Each token is a word with its own cells and its sentence."""
    directory, tables = export_nkjp(tmp_path)
    rows = extract(directory, tables, tmp_path)
    assert [(r["word"], r["source_row"], r["token_index"]) for r in rows] == [
        ("Kot", "1", "1"),
        ("śpi", "1", "2"),
        ("Pies", "2", "1"),
    ]
    assert [r["lemmas"] for r in rows] == ['"kot"', '"spać"', '"pies"']
    assert [r["nps"] for r in rows] == ["false", "true", "false"]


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
    summary = load_yaml((directory / "SUMMARY.yaml").read_text("utf-8"))
    rows = extract(directory, summary["tables"]["nkjp1m"], tmp_path)
    assert [r["word"] for r in rows] == ['\\"', "\\\\", 'a\\"b\\\\c']
    assert [r["lemmas"] for r in rows] == ['"\\""', '"\\\\"', '"a\\"b\\\\c"']
    assert [r["poses"] for r in rows] == ['"interp"', '"xxx"', '"subst"']
    assert [r["cposes"] for r in rows] == ['"Punct"', '"X"', '"N"']
    assert [r["nps"] for r in rows] == ["false", "true", "false"]


def write_ccpl(root: Path, records: list[dict[str, Any]]) -> None:
    """Write a Stage 00a export of CCPL, one file."""
    name = "ccpl.zip"
    path = root / "ccpl" / name / "records.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(json.dumps(row) + "\n" for row in records), encoding="utf-8"
    )
    columns = [
        "member",
        "layer",
        "node_path",
        "tag",
        "id",
        "record",
        "dataset",
    ]
    table = {
        "path": path.relative_to(root).as_posix(),
        "columns": columns,
        "json_columns": ["record"],
    }
    (root / "SUMMARY.yaml").write_text(
        dump_yaml({"tables": {"ccpl": {name: {"records": table}}}}),
        encoding="utf-8",
    )


def test_ccpl_words_are_found_from_the_rows_of_tokens(
    tmp_path: Path,
) -> None:
    """Valid CCPL tokens stay active; broken XML tokens defer."""

    def analysed(text: str, base: str, ctag: str) -> dict[str, Any]:
        return {
            "tag": "tok",
            "children": [
                {"tag": "orth", "text": text},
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

    records = [
        {
            **ccpl_record(
                [
                    analysed("a", "a", "conj"),
                    {"tag": "ns"},
                    analysed("kot", "kot", "subst:sg:nom:m2"),
                ]
            )
        },
        {**ccpl_record([analysed("i", "i", "conj")]), "id": "s2"},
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
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=tmp_path / "words",
            sources=("ccpl",),
        )
    )
    directory = result.summary_path.parent
    summary = load_yaml((directory / "SUMMARY.yaml").read_text("utf-8"))
    tables = summary["tables"]["ccpl"]
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    table = extract_words(RawSource(directory, "ccpl", tables), scratch)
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
    """Nothing reads the analyses outside of the tokens."""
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
