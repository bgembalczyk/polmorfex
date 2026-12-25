"""Helper functions for the Stage 00c word adapters."""

import json
from itertools import groupby
from typing import TYPE_CHECKING, Any
from xml.etree.ElementTree import Element

from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words.normalized import Normalized

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator

    from polmorfex.pipeline.normalized_words.types import RowAdapter
    from polmorfex.readers import Entry


def text(row: Row, name: str) -> str:
    """Return the cell ``name`` of ``row``, undoing JSON escapes."""
    value = row.get(name, "")
    if "\\" in value:
        decoded: str = json.loads(f'"{value}"')
        return decoded
    return value


def json_fields(row: Row) -> dict[str, Any]:
    """Return the cells of ``row`` that hold JSON, decoded."""
    return {
        ("word" if key == "raw_word" else key): json.loads(value)
        for key, value in row.items()
        if key
        not in {
            "word",
            "source_file",
            "source_table",
            "source_row",
            "source_field",
            "dataset",
            "headword",
            "sense_position",
            "item",
        }
        and value
    }


def records(rows: Iterable[Row]) -> Iterator[Row]:
    """Yield the first row of each source record."""
    for _, group in groupby(
        rows,
        key=lambda row: (
            row["source_file"],
            row["source_table"],
            row["source_row"],
        ),
    ):
        yield next(group)


def adapt(
    rows: Iterable[Row],
    adapter: RowAdapter,
    *,
    once: bool = True,
    field: str | None = None,
) -> Iterator[Normalized]:
    """Apply ``adapter`` to ``rows``, keeping each source row."""
    for row in records(rows) if once else rows:
        for entry in adapter(row):
            yield Normalized(
                entry,
                row if field is None else Row({**row, "source_field": field}),
            )


def tabular(
    row: Row,
    columns: tuple[str, ...],
    parser: Callable[[Iterable[str]], Iterator[Entry]],
) -> Iterator[Entry]:
    """Parse the ``columns`` of ``row`` as one tab-separated line."""
    yield from parser(("\t".join(text(row, key) for key in columns),))


def element(data: dict[str, Any]) -> Element:
    """Rebuild an XML element from its JSON data."""
    elem = Element(data["tag"], data.get("attributes", {}))
    elem.text = data.get("text")
    elem.tail = data.get("tail")
    for child in data.get("children", []):
        elem.append(element(child))
    return elem
