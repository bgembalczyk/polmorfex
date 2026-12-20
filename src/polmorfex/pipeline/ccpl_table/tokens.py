"""Token functions of the ``ccpl_table`` stage."""

import json
from typing import Any

from polmorfex.pipeline.ccpl_table.constants import (
    DISAMBIGUATED,
    SEGMENTS,
    TOKEN_COLUMNS,
    TOKEN_KEYS,
)
from polmorfex.pipeline.ccpl_table.functions import check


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
        SEGMENTS: [],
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
            text_of(element, frozenset({"tag", "attributes", "text", "tail"}))
    return columns


def build_token(cells: dict[str, str]) -> dict[str, Any]:
    """Return the token that the cells of a row of tokens hold."""
    value = {name: json.loads(cells[name]) for name in TOKEN_COLUMNS}
    orth: dict[str, Any] = {"tag": "orth"}
    if value["orth"] is not None:
        orth["text"] = value["orth"]
    children = [orth]
    bases = value["lex.base"]
    ctags = value["lex.ctag"]
    if not isinstance(bases, list):
        bases = [bases]
    if not isinstance(ctags, list):
        ctags = [ctags]
    for base, ctag in zip(bases, ctags, strict=True):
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
    token: dict[str, Any] = {"tag": "tok", "children": children}
    if value[SEGMENTS]:
        token[SEGMENTS] = value[SEGMENTS]
    return token
