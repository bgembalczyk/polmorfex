"""JSONL row parsing and scattered-row lookup for Stage 00b."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import escape, json_text
from polmorfex.pipeline.derived_rows import scattered_lines
from polmorfex.pipeline.lifted_tables.row import Row

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence
    from pathlib import Path


def parse_jsonl_rows(
    lines: Iterable[str | bytes], file: str, summary: dict[str, Any]
) -> Iterator[Row]:
    """Return the cells of each of the Stage 00a JSON ``lines``."""
    structured = set(summary["json_columns"])
    defaults = dict.fromkeys(summary["columns"], "")
    for line in lines:
        values = json.loads(line)
        cells = Row(defaults)
        for key, value in values.items():
            cells[key] = (
                json_text(value) if key in structured else escape(str(value))
            )
        if file.endswith(".useg") and "annotation_json" in values:
            annotation = values["annotation_json"]
            cells["annotation_json"] = escape(
                annotation
                if isinstance(annotation, str)
                else json.dumps(annotation, ensure_ascii=False)
            )
        yield cells


def read_scattered_rows(
    tables: Sequence[tuple[Path, str, dict[str, Any]]], key_column: str
) -> dict[str, list[Row]]:
    """Return the rows of the keys that stand in several places.

    ``tables`` are the path, file and summary of Stage 00a tables read
    one after the other.
    """
    found: dict[str, list[Row]] = {}
    described = {path: (file, summary) for path, file, summary in tables}
    for path, line in scattered_lines(tuple(described), key_column):
        for row in parse_jsonl_rows((line,), *described[path]):
            found.setdefault(row[key_column], []).append(row)
    return found
