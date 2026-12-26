"""Helpers for building and checking CCPL records (REF-397)."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.source_words.raw_source import RawSource

if TYPE_CHECKING:
    from pathlib import Path

import json
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import (
    dump_yaml,
)
from polmorfex.source_modules.ccpl.table import TOKEN_ROWS, Found, split_record
from tests.helpers.constants import JSON_COLUMNS, Token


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
    chunk = {"tag": "chunk", "attributes": {"id": "s1"}, "children": children}
    return {"id": "s1", "record": json.dumps(chunk), "dataset": "ccpl"}


def sentence(children: list[dict[str, Any]]) -> dict[str, str]:
    """Return the cells of the sentence of CCPL ``children``."""
    return split_record(ccpl_record(children))


def error_record() -> dict[str, str]:
    """Return a Stage 00a CCPL row of a document that did not parse."""
    payload = {
        "parse_error": "mismatched tag",
        "raw_xml": "<tok><orth>a</orth></tok>",
    }
    return {"id": "", "record": json.dumps(payload), "dataset": "ccpl"}


def extract(directory: Path, tables: dict[str, Any], tmp: Path) -> list[Any]:
    """Return the rows of the word table of the NKJP1M export."""
    scratch = tmp / "scratch"
    scratch.mkdir()
    table = RawSource(directory, "nkjp1m", tables).extract_words(scratch)
    header, *lines = table.read_text(encoding="utf-8").splitlines()
    return [
        dict(zip(header.split("\t"), line.split("\t"), strict=True))
        for line in lines
    ]


def write_ccpl(root: Path, records: list[dict[str, Any]]) -> None:
    """Write a Stage 00a export of CCPL, one file."""
    name = "ccpl.zip"
    path = root / "ccpl" / name / "records.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(json.dumps(item) + "\n" for item in records), encoding="utf-8"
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


def tok(form: str, base: str, ctag: str) -> str:
    """Return the XML of an analysed token."""
    return (
        f"<tok>\n <orth>{form}</orth>\n"
        f'<lex disamb="1"><base>{base}</base><ctag>{ctag}</ctag></lex>\n'
        "</tok>\n"
    )


def ccpl_token_row(
    orth: str | None,
    base: str | list[str],
    ctag: str | list[str],
    *,
    ns: bool = False,
) -> dict[str, str]:
    """Build one unwrapped CCPL row mapping."""
    return {
        "orth": json.dumps(orth, ensure_ascii=False),
        "lex.base": json.dumps(base, ensure_ascii=False),
        "lex.ctag": json.dumps(ctag, ensure_ascii=False),
        "ns": "true" if ns else "false",
    }


def ccpl_recovery_forms(found: list[Found]) -> list[str]:
    """Return the forms of the recovered tokens."""
    return [item.token["orth"] for item in found]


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


def ccpl_merge_sentence(
    tokens: list[Token], joined: set[int]
) -> dict[str, str]:
    """Return a sentence with an ``ns`` after the tokens ``joined``."""
    children: list[dict[str, Any]] = []
    for number, (form, base, ctag) in enumerate(tokens):
        children.append(token_node(form, base, ctag))
        if number in joined:
            children.append({"tag": "ns"})
    sentence = {
        "tag": "sentence",
        "attributes": {"id": "s1"},
        "children": children,
    }
    return {"id": "s1", "record": json.dumps(sentence), "dataset": "ccpl"}


def merge(tokens: list[Token], joined: set[int]) -> list[dict[str, Any]]:
    """Return the rows of tokens of the sentence, decoded."""
    sentence_row = split_record(ccpl_merge_sentence(tokens, joined))
    rows = TOKEN_ROWS.explode(sentence_row, 1)
    return [
        {
            name: json.loads(value) if name in JSON_COLUMNS else value
            for name, value in token_row.items()
        }
        for token_row in rows
    ]


def ccpl_merge_forms(rows: list[dict[str, Any]]) -> list[str]:
    """Return the forms of the rows."""
    return [token_row["orth"] for token_row in rows]
