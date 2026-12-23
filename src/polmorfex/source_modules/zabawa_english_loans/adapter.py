"""The Stage 00c adapter of ``zabawa_english_loans``."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words.functions import text
from polmorfex.source_modules.zabawa_english_loans.functions import (
    loan_entries,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.types import Row
    from polmorfex.readers import Entry


def zabawa(row: Row) -> Iterator[Entry]:
    """Parse a loanword row into entries."""
    yield from loan_entries(text(row, "loan"))
