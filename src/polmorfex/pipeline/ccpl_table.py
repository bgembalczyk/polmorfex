"""The Stage 00b table of CCPL: a row for each token of a sentence.

A Stage 00a record of CCPL is a sentence, or a document without
sentences, as a tree. Stage 00b spreads the tags directly under it over
columns: ``ns`` (the tokens followed by no space), ``lex`` and
``chunk``, and for the tokens (the ``tok`` tags) the columns of their
content, below. ``token_rows`` gives every token a row. A document that
is not well-formed XML keeps its ``parse_error`` and ``raw_xml``. The
document, layer, path and tag of the record are not kept.

A token holds one ``orth`` (the form), one or more ``lex`` (an analysis
with its ``base`` and ``ctag``, always marked ``disamb="1"``) and any
number of ``ann`` (a ``chan`` of proper names, maybe the ``head``, and
a number as ``text``), in this order. The columns are ``orth``,
``lex.base``, ``lex.ctag``, ``ann.chan``, ``ann.head`` and ``ann.text``;
the ones of ``lex`` and ``ann`` are lists with one element for each of
them. The whitespace between elements is not kept, and nothing else
than what the columns hold is accepted.
"""

import json
from typing import Any

from polmorfex.pipeline.token_rows import TokenRows

SENTENCE_COLUMNS = (
    "id",
    "orth",
    "lex.base",
    "lex.ctag",
    "ann.chan",
    "ann.head",
    "ann.text",
    "ns",
    "lex",
    "chunk",
    "parse_error",
    "raw_xml",
    "dataset",
)
COLUMNS = SENTENCE_COLUMNS
JSON_COLUMNS = tuple(name for name in COLUMNS if name not in {"id", "dataset"})
# The columns of the content of a token: one element for each token.
TOKEN_COLUMNS = (
    "orth",
    "lex.base",
    "lex.ctag",
    "ann.chan",
    "ann.head",
    "ann.text",
)
# Each token has a row: its content, and whether a space follows it.
TOKEN_ROWS = TokenRows(
    TOKEN_COLUMNS, positions=("ns",), shared=("id", "dataset")
)
# The tags whose elements are listed in a column of their own.
LISTED = ("tok", "lex", "chunk")
NS = "ns"
ERROR_KEYS = frozenset({"parse_error", "raw_xml"})
RECORD_KEYS = frozenset({"tag", "attributes", "text", "tail", "children"})
CHILD_KEYS = frozenset({"tag", "tail"})
TOKEN_KEYS = frozenset({"tag", "text", "tail", "children"})
DISAMBIGUATED = {"disamb": "1"}


def json_text(value: object) -> str:
    """Return ``value`` as compact JSON text."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def check(*, valid: bool, record: dict[str, Any]) -> None:
    """Refuse a record whose content the columns would not keep."""
    if not valid:
        msg = f"CCPL record has content outside the columns: {record}"
        raise ValueError(msg)


def blank(value: object) -> bool:
    """Tell whether ``value`` is missing or only white space."""
    return value is None or (isinstance(value, str) and not value.strip())


def text_of(element: dict[str, Any], keys: frozenset[str]) -> str | None:
    """Return the text of an ``element`` with only the ``keys``."""
    check(
        valid=element.keys() <= keys and blank(element.get("tail")),
        record=element,
    )
    text = element.get("text")
    check(valid=text is None or isinstance(text, str), record=element)
    return text


def split_token(token: dict[str, Any]) -> dict[str, Any]:
    """Return the content of a CCPL ``token`` as its columns."""
    check(
        valid=token.keys() <= TOKEN_KEYS
        and token.get("tag") == "tok"
        and blank(token.get("text"))
        and blank(token.get("tail")),
        record=token,
    )
    elements = token.get("children") or []
    tags = [element.get("tag") for element in elements]
    rest = tags[1:]
    check(
        valid=tags[:1] == ["orth"]
        and all(tag in {"lex", "ann"} for tag in rest)
        and rest == sorted(rest, key=("lex", "ann").index),
        record=token,
    )
    columns: dict[str, Any] = {
        "orth": text_of(elements[0], frozenset({"tag", "text", "tail"})),
        "lex.base": [],
        "lex.ctag": [],
        "ann.chan": [],
        "ann.head": [],
        "ann.text": [],
    }
    for element in elements[1:]:
        if element["tag"] == "lex":
            check(
                valid=element.keys()
                <= {"tag", "attributes", "children", "tail"}
                and element.get("attributes") == DISAMBIGUATED
                and blank(element.get("tail"))
                and [c.get("tag") for c in element.get("children", [])]
                == ["base", "ctag"],
                record=element,
            )
            base, ctag = element["children"]
            keys = frozenset({"tag", "text"})
            columns["lex.base"].append(text_of(base, keys))
            columns["lex.ctag"].append(text_of(ctag, keys))
        else:
            attributes = element.get("attributes", {})
            check(
                valid=isinstance(attributes.get("chan"), str)
                and attributes.keys() <= {"chan", "head"},
                record=element,
            )
            columns["ann.chan"].append(attributes["chan"])
            columns["ann.head"].append(attributes.get("head"))
            columns["ann.text"].append(
                text_of(
                    element, frozenset({"tag", "attributes", "text", "tail"})
                )
            )
    return columns


def build_token(cells: dict[str, str]) -> dict[str, Any]:
    """Return the token that the cells of a row of tokens hold."""
    value = {name: json.loads(cells[name]) for name in TOKEN_COLUMNS}
    orth: dict[str, Any] = {"tag": "orth"}
    if value["orth"] is not None:
        orth["text"] = value["orth"]
    children = [orth]
    for base, ctag in zip(value["lex.base"], value["lex.ctag"], strict=True):
        children.append(
            {
                "tag": "lex",
                "attributes": dict(DISAMBIGUATED),
                "children": [
                    {"tag": "base", "text": base},
                    {"tag": "ctag", "text": ctag},
                ],
            }
        )
    for chan, head, text in zip(
        value["ann.chan"], value["ann.head"], value["ann.text"], strict=True
    ):
        attributes = {"chan": chan} | ({} if head is None else {"head": head})
        children.append({"tag": "ann", "attributes": attributes, "text": text})
    return {"tag": "tok", "children": children}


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
        return row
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
    tokens = [split_token(node) for node in found["tok"]]
    for name in TOKEN_COLUMNS:
        if tokens:
            row[name] = json_text([token[name] for token in tokens])
    for tag in ("lex", "chunk"):
        row[tag] = json_text(found[tag]) if found[tag] else ""
    row[NS] = json_text(follows) if follows else ""
    return row
