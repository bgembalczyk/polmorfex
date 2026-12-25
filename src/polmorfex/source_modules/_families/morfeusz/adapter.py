"""Adapter shared by the Morfeusz-tabular sources."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words.functions import text
from polmorfex.source_modules._families.morfeusz.constants import (
    MORFEUSZ_COLUMNS,
)
from polmorfex.source_modules._families.morfeusz.entries import tab_entry

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.lifted_tables.row import Row
    from polmorfex.readers.base import Entry


def morfeusz(row: Row) -> Iterator[Entry]:
    """Parse a Morfeusz row into an entry."""
    yield tab_entry([text(row, key) for key in MORFEUSZ_COLUMNS])
