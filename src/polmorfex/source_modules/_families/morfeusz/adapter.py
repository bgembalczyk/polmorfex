"""Morfeusz adapter for the Stage 00c word normalizers."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words.functions import text
from polmorfex.source_modules._families.morfeusz.constants import (
    MORFEUSZ_COLUMNS,
)
from polmorfex.source_modules._families.morfeusz.tab_reader import TabReader

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.types import Row
    from polmorfex.readers import Entry

__all__ = ["morfeusz"]


def morfeusz(row: Row) -> Iterator[Entry]:
    """Parse a Morfeusz row into an entry."""
    yield TabReader.parse_entry([text(row, key) for key in MORFEUSZ_COLUMNS])
