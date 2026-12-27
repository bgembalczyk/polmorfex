"""Text helpers: homonym splitting, plain text and JSON cell values."""

import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping


from polmorfex.source_modules.obserwatorium_uw.cleanup.constants import (
    _SPACE,
    _URL_TAIL,
    _ZERO_WIDTH,
    HOMONYM,
)


def split_homonym(headword: str) -> tuple[str, str]:
    """Split a final roman homonym number off ``headword``."""
    match = HOMONYM.match(headword)
    return (match[1], match[2] or "") if match else (headword, "")


def _plain(text: str) -> str:
    """Drop zero-width characters and collapse white space."""
    return _SPACE.sub(" ", _ZERO_WIDTH.sub("", text)).strip()


def _url_key(url: str) -> str:
    """Return ``url`` without its query and final slash."""
    return _URL_TAIL.sub("", url).rstrip("/")


def _value(row: Mapping[str, str], column: str) -> str:
    """Return the decoded string of a JSON cell, else nothing."""
    cell = row.get(column, "")
    return str(json.loads(cell) or "") if cell else ""
