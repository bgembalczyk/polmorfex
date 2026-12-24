"""Parsers for the lexical source formats."""

from typing import TYPE_CHECKING

from polmorfex.readers.base import (
    TAB_TAG_COL,
    Parser,
    Record,
    RichParser,
    RichRecord,
    find_tab_data_offset,
    iter_tab_rows,
    tab_meta,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from pathlib import Path

__all__ = [
    "DATA_OFFSETS",
    "RICH_PARSERS",
    "parse_tab",
    "parse_tab_rich",
]


def parse_tab(lines_iter: Iterable[str]) -> Iterator[Record]:
    """Parse a Morfeusz dictionary, skipping comments and copyright."""
    for parts in iter_tab_rows(lines_iter):
        yield parts[0], [parts[1].split(":", 1)[0]]


def parse_tab_rich(lines_iter: Iterable[str]) -> Iterator[RichRecord]:
    """Parse Morfeusz rows with metadata flags and raw tag."""
    for parts in iter_tab_rows(lines_iter):
        tag = parts[TAB_TAG_COL].strip() if len(parts) > TAB_TAG_COL else ""
        yield parts[0], [parts[1].split(":", 1)[0]], tab_meta(parts), tag


RICH_PARSERS: dict[Parser, RichParser] = {
    parse_tab: parse_tab_rich,
}

# Maps a parser to a function returning the byte offset of the start of
# its data within a plain file; parsers absent from the dict start at 0.
DATA_OFFSETS: dict[Parser, Callable[[Path], int]] = {
    parse_tab: find_tab_data_offset,
}
