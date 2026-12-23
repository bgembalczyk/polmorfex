"""The Stage 00c adapter of ``it_english_borrowings``."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words.functions import records, text
from polmorfex.source_modules.it_english_borrowings.functions import (
    it_borrowing_entries,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.pipeline.types import Normalized, Row


def borrowings(rows: Iterable[Row]) -> Iterator[Normalized]:
    """Normalize the rows of the IT English borrowings."""
    for row in records(rows):
        for entry, field in it_borrowing_entries(
            text(row, "polonized"), text(row, "polish_equivalent")
        ):
            yield entry, {**row, "source_field": field}
