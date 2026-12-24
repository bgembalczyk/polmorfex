"""Parsing helpers shared by the per-source readers."""

import json
import re
from typing import TYPE_CHECKING, Any

from polmorfex.core.functions import split_tsv_line
from polmorfex.readers.base.constants import NOT_TEXT, TOKEN
from polmorfex.readers.base.entry import Entry
from polmorfex.readers.base.inflection_meta import InflectionMeta

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path

    from polmorfex.readers.base.types import Parser, RichParser, RichRecord


def plain_as_rich(
    parser: Parser,
) -> RichParser:
    """Wrap a plain ``Parser`` to emit empty metadata and tag fields."""

    def parse(lines_iter: Iterable[str]) -> Iterator[RichRecord]:
        """Yield rich records with empty metadata fields."""
        for form, lemmas in parser(lines_iter):
            yield form, lemmas, int(InflectionMeta.NONE), ""

    return parse


def single_word(text: str) -> str:
    """Return ``text`` if it is one word, else nothing."""
    parts = text.split()
    return parts[0] if len(parts) == 1 else ""


def joined(values: set[str]) -> str:
    """Join non-empty values sorted and separated by ``|``."""
    return "|".join(sorted(values - {""}))


def text_lines(path: Path) -> Iterator[str]:
    """Yield UTF-8 lines from ``path``."""
    with path.open(encoding="utf-8") as handle:
        yield from handle


def cells(path: Path) -> Iterator[list[str]]:
    """Yield the rows of a TSV under its header."""
    rows = text_lines(path)
    next(rows)
    for line in rows:
        yield split_tsv_line(line)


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


def tokens(text: str) -> Iterator[Entry]:
    """Split running text into counted words."""
    for token in TOKEN.findall(NOT_TEXT.sub(" ", text)):
        # An underscore is left by account names and hashtags.
        if "_" not in token:
            yield Entry(token, token=True)


def slang_headword(headword: str) -> Iterator[Entry]:
    """Split a slang headword into single-word entries."""
    for word in variants(headword, "/"):
        # ``w/e`` splits into letters; a hyphen starts a suffix.
        if len(word) > 1 and not word.startswith("-"):
            yield Entry(word, word, qualifiers="slang")
