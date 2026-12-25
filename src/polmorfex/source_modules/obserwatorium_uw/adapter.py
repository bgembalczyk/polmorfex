"""The Stage 00c adapter of ``obserwatorium_uw``."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words.functions import json_fields, text
from polmorfex.source_modules.obserwatorium_uw.functions import uw_entries

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.lifted_tables.row import Row
    from polmorfex.readers import Entry


def uw(row: Row) -> Iterator[Entry]:
    """Parse an observatory headword row into entries."""
    data = json_fields(row)
    data["headword"] = text(row, "word")
    yield from uw_entries(data)
