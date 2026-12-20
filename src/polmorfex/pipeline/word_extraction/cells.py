"""Cell helpers of the ``word_extraction`` stage."""

import json

from polmorfex.pipeline.word_extraction.constants import ESCAPE


def escape(value: str) -> str:
    """Escape ``value`` for a tab-separated cell."""
    return (
        json.dumps(value, ensure_ascii=False)[1:-1]
        if ESCAPE.search(value)
        else value
    )


def unescape(value: str) -> str:
    """Undo the escaping done by ``escape``."""
    if "\\" in value:
        decoded: str = json.loads(f'"{value}"')
        return decoded
    return value


def json_text(value: object) -> str:
    """Return ``value`` as compact JSON text."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def cell_value(raw: str, *, json_cell: bool) -> str:
    """Return the text of a raw cell, decoding JSON when needed."""
    if not raw:
        return ""
    if not json_cell:
        return unescape(raw)
    value = json.loads(raw)
    return value if isinstance(value, str) else ""
