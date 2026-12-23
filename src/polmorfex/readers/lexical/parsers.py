"""Parsers for the lexical source formats."""

from typing import TYPE_CHECKING

from polmorfex.readers.base import (
    TAB_TAG_COL,
    Parser,
    Record,
    RichParser,
    RichRecord,
    iter_tab_rows,
    tab_meta,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator


def parse_tab(lines_iter: Iterable[str]) -> Iterator[Record]:
    """Parse a Morfeusz dictionary, skipping comments and copyright."""
    for parts in iter_tab_rows(lines_iter):
        yield parts[0], [parts[1].split(":", 1)[0]]


def parse_tab_rich(lines_iter: Iterable[str]) -> Iterator[RichRecord]:
    """Parse Morfeusz rows with metadata flags and raw tag."""
    for parts in iter_tab_rows(lines_iter):
        tag = parts[TAB_TAG_COL].strip() if len(parts) > TAB_TAG_COL else ""
        yield parts[0], [parts[1].split(":", 1)[0]], tab_meta(parts), tag


# Parsers of the XML members of an archive, by the parser of the source.
ARCHIVE_MEMBER_PARSERS: dict[
    Parser, Callable[[bytes], Iterator[RichRecord]]
] = {}
RICH_PARSERS: dict[Parser, RichParser] = {
    parse_tab: parse_tab_rich,
}
