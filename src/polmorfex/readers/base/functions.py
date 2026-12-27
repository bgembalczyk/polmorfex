"""Parsing helpers shared by the per-source readers."""

import json
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


def json_values(path: Path) -> Iterator[Any]:
    """Yield the JSON values of a file, on one line or many each."""
    text = path.read_text(encoding="utf-8").strip()
    decoder = json.JSONDecoder()
    position = 0
    while position < len(text):
        value, position = decoder.raw_decode(text, position)
        yield value
        while position < len(text) and text[position].isspace():
            position += 1
