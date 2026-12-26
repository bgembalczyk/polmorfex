"""Adapter shared by the Kaikki Wiktionary sources."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words.normalized import Normalized
from polmorfex.source_modules._families.kaikki.entries import kaikki_entries

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator


def kaikki(
    rows: Iterable[Row],
    form_source: str | None,
    lists: tuple[str, ...],
) -> Iterator[Normalized]:
    """Normalize the rows of a Kaikki Wiktionary dump."""
    for row in Row.records(rows):
        for entry, field in kaikki_entries(
            row.json_fields(), form_source, lists
        ):
            yield Normalized(entry, Row({**row, "source_field": field}))
