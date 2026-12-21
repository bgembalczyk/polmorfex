"""Escaping and unescaping of values inside TSV cells."""

import json

from polmorfex.core.io.constants import ESCAPE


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
