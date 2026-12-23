"""The Stage 00c adapter of ``ban_pl_vulgarisms``."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words.functions import text
from polmorfex.readers import Entry

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.types import Row


def vulgar(row: Row) -> Iterator[Entry]:
    """Parse a vulgarism row into an entry marked ``wulg.``."""
    yield Entry(text(row, "word").strip(), qualifiers="wulg.")
