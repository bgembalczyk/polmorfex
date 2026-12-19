"""The Stage 00b table of CCPL: a row for each token of a sentence.

A Stage 00a record of CCPL is a sentence, or a document without
sentences, as a tree. Stage 00b spreads the tags directly under it over
columns: ``tok`` (the tokens), ``ns`` (the tokens followed by no space),
``lex`` and ``chunk``. The keys of the tokens are columns of their own,
``tok.key``, and ``token_rows`` gives every token a row. A document
that is not well-formed XML keeps its ``parse_error`` and ``raw_xml``.
The document, layer, path and tag of the record are not kept.
"""

import json
from typing import Any

from polmorfex.pipeline.lifted_tables import SEPARATOR, Lift
from polmorfex.pipeline.token_rows import TokenRows

SENTENCE_COLUMNS = (
    "id",
    "tok",
    "ns",
    "lex",
    "chunk",
    "parse_error",
    "raw_xml",
    "dataset",
)
SENTENCE_JSON = ("tok", "ns", "lex", "chunk", "parse_error", "raw_xml")
# The keys of the tokens become columns, ``tok.key``.
TOKEN_KEYS = ("tag", "text", "tail", "children")
LIFT = Lift(lists={"tok": TOKEN_KEYS})
COLUMNS = tuple(LIFT.columns_of(SENTENCE_COLUMNS))
JSON_COLUMNS = tuple(LIFT.json_columns_of(SENTENCE_COLUMNS, SENTENCE_JSON))
DESCRIBED = LIFT.describe(SENTENCE_COLUMNS)
# Each token has a row: its keys, and whether a space follows it.
TOKEN_ROWS = TokenRows(
    tuple(f"tok{SEPARATOR}{key}" for key in TOKEN_KEYS),
    positions=("ns",),
    shared=("id", "dataset"),
)
# The tags whose elements are listed in a column of their own.
LISTED = ("tok", "lex", "chunk")
NS = "ns"
ERROR_KEYS = frozenset({"parse_error", "raw_xml"})
RECORD_KEYS = frozenset({"tag", "attributes", "text", "tail", "children"})
CHILD_KEYS = frozenset({"tag", "tail"})


def json_text(value: object) -> str:
    """Return ``value`` as compact JSON text."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def check(*, valid: bool, record: dict[str, Any]) -> None:
    """Refuse a record whose content the columns would not keep."""
    if not valid:
        msg = f"CCPL record has content outside the columns: {record}"
        raise ValueError(msg)


def split_record(cells: dict[str, str]) -> dict[str, str]:
    """Spread the record of one Stage 00a CCPL row over the columns.

    ``ns`` lists, for each ``ns`` element, the number (from 0) of the
    token it follows, or -1 if it comes first.
    """
    record = json.loads(cells["record"])
    row = dict.fromkeys(SENTENCE_COLUMNS, "")
    row["id"] = cells["id"]
    row["dataset"] = cells["dataset"]
    if record.keys() >= ERROR_KEYS:
        check(valid=record.keys() == ERROR_KEYS, record=record)
        row["parse_error"] = json_text(record["parse_error"])
        row["raw_xml"] = json_text(record["raw_xml"])
        return LIFT.split_cells(row)
    check(
        valid=record.keys() <= RECORD_KEYS
        and set(record.get("attributes", {})) <= {"id"}
        and not (record.get("text") or "").strip()
        and not (record.get("tail") or "").strip(),
        record=record,
    )
    found: dict[str, list[Any]] = {tag: [] for tag in LISTED}
    follows: list[int] = []
    for child in record.get("children", []):
        tag = child["tag"]
        if tag == NS:
            check(
                valid=child.keys() <= CHILD_KEYS
                and not (child.get("tail") or "").strip(),
                record=child,
            )
            follows.append(len(found["tok"]) - 1)
        else:
            check(valid=tag in found, record=child)
            found[tag].append(child)
    for tag, nodes in found.items():
        row[tag] = json_text(nodes) if nodes else ""
    row[NS] = json_text(follows) if follows else ""
    return LIFT.split_cells(row)
