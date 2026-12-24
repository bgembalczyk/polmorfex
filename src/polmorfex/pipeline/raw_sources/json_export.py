"""JSON exporters of the ``raw_sources`` stage."""

import gzip
import json
from typing import TYPE_CHECKING

from polmorfex.readers import json_values

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence
    from pathlib import Path
    from typing import Any

    from polmorfex.pipeline.raw_sources.tables import Tables


def json_records(path: Path) -> Iterator[dict[str, Any]]:
    """Yield the records of a JSON or JSON Lines file."""
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    yield json.loads(line)
    else:
        yield from json_values(path)


def json_table(
    tables: Tables, records: Iterable[dict[str, Any]], columns: Sequence[str]
) -> None:
    """Write JSON objects, preserving absent and null fields."""
    names = ("split", *columns) if tables.split else tuple(columns)
    table = tables.jsonl("records", names, columns)
    for record in records:
        row: dict[str, object] = (
            {"split": tables.split, **record} if tables.split else record
        )
        tables.record(table, row)


def export_json(tables: Tables, path: Path) -> None:
    """Export a JSON file."""
    table = tables.jsonl("records", ())
    columns: set[str] = set()
    for raw_record in json_records(path):
        record: dict[str, object] = (
            {"split": tables.split, **raw_record}
            if tables.split
            else raw_record
        )
        columns.update(record)
        tables.record(table, record)
    names = sorted(columns)
    table.set_columns((*names, "dataset"), names)
