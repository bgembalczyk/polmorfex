"""Parsing helpers shared by the per-source readers."""

import json
import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


def single_word(text: str) -> str:
    """Return ``text`` if it is one word, else nothing."""
    parts = text.split()
    return parts[0] if len(parts) == 1 else ""


def joined(values: set[str]) -> str:
    """Join non-empty values sorted and separated by ``|``."""
    return "|".join(sorted(values - {""}))


def variants(cell: str, separators: str = "/,") -> Iterator[str]:
    """Split a cell listing spellings; leave out remarks and phrases."""
    for variant in re.split(f"[{separators}]", re.sub(r"\(.*?\)", "", cell)):
        if word := single_word(variant.strip(" ?")):
            yield word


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
