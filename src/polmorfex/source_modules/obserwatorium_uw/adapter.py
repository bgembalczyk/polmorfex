"""The Stage 00c adapter of ``obserwatorium_uw``."""

from typing import TYPE_CHECKING

from polmorfex.source_modules.obserwatorium_uw.functions import uw_entries

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.lifted_tables.row import Row
    from polmorfex.readers import Entry


def uw(row: Row) -> Iterator[Entry]:
    """Parse an observatory headword row into entries."""
    data = row.json_fields()
    data["headword"] = row.text("word")
    yield from uw_entries(data)
