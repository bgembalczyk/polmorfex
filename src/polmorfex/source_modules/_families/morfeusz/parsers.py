"""Parsers for the Morfeusz tab format."""

from typing import TYPE_CHECKING

from polmorfex.source_modules._families.morfeusz.constants import TAB_TAG_COL
from polmorfex.source_modules._families.morfeusz.functions import (
    iter_tab_rows,
    tab_meta,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.readers.base import Record, RichRecord

__all__ = ["parse_tab", "parse_tab_rich"]


def parse_tab(lines_iter: Iterable[str]) -> Iterator[Record]:
    """Parse a Morfeusz dictionary, skipping comments and copyright."""
    for parts in iter_tab_rows(lines_iter):
        yield parts[0], [parts[1].split(":", 1)[0]]


def parse_tab_rich(lines_iter: Iterable[str]) -> Iterator[RichRecord]:
    """Parse Morfeusz rows with metadata flags and raw tag."""
    for parts in iter_tab_rows(lines_iter):
        tag = parts[TAB_TAG_COL].strip() if len(parts) > TAB_TAG_COL else ""
        yield parts[0], [parts[1].split(":", 1)[0]], tab_meta(parts), tag
