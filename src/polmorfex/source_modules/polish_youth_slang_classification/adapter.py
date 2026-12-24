"""The Stage 00c adapter of ``polish_youth_slang_classification``."""

from typing import TYPE_CHECKING

from polmorfex.source_modules._families.slang_dictionaries.adapter import slang
from polmorfex.source_modules._families.token_corpora.adapter import token

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.types import Row
    from polmorfex.readers import Entry


def youth(row: Row) -> Iterator[Entry]:
    """Parse a youth-slang row according to its source field."""
    if row["source_field"] == "słowo slangowe":
        yield from slang(row)
    else:
        yield from token(row)
