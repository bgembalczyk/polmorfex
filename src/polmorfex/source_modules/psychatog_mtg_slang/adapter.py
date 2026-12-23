"""The Stage 00c adapter of ``psychatog_mtg_slang``."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words.functions import text
from polmorfex.readers import Entry

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.types import Row


def psych(row: Row) -> Iterator[Entry]:
    """Yield a token entry for the paragraph HTML of a row."""
    if row["source_field"] == "html":
        yield Entry(text(row, "word"), token=True)
