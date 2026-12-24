"""The Stage 00c adapter of ``mtg_sociolect_wojcik``."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words.functions import text
from polmorfex.source_modules._families.token_corpora.adapter import tokens
from polmorfex.source_modules.mtg_sociolect_wojcik.constants import (
    MTG_METADATA,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.types import Row
    from polmorfex.readers import Entry


def mtg(row: Row) -> Iterator[Entry]:
    """Parse the tokens of an MTG dictionary entry."""
    yield from tokens(MTG_METADATA.sub(" ", text(row, "entry_text")))
