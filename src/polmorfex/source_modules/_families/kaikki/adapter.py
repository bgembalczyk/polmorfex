"""Adapter shared by the Kaikki Wiktionary sources."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words.functions import (
    json_fields,
    records,
)
from polmorfex.pipeline.normalized_words.normalized import Normalized
from polmorfex.readers.lexical import kaikki_entries

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator


def kaikki(
    rows: Iterable[Row],
    form_source: str | None,
    lists: tuple[str, ...],
) -> Iterator[Normalized]:
    """Normalize the rows of a Kaikki Wiktionary dump."""
    for row in records(rows):
        for entry, field in kaikki_entries(
            json_fields(row), form_source, lists
        ):
            yield Normalized(entry, Row({**row, "source_field": field}))
