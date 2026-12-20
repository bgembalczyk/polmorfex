"""Stage 00b: word-level tables retaining each source's native data."""

import json
import re
from typing import TYPE_CHECKING, Any

from polmorfex.core.functions import split_tsv_line
from polmorfex.pipeline.source_words.constants import (
    BASE_COLUMNS,
    ESCAPE,
    TOKEN,
)
from polmorfex.pipeline.source_words.dataclasses import (
    RawSource,
    Record,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from pathlib import Path

    from polmorfex.pipeline.source_words.word_table import WordTable


def escape(value: str) -> str:
    """Escape ``value`` for a tab-separated cell."""
    return (
        json.dumps(value, ensure_ascii=False)[1:-1]
        if ESCAPE.search(value)
        else value
    )


def unescape(value: str) -> str:
    """Undo the escaping done by ``escape``."""
    if "\\" in value:
        decoded: str = json.loads(f'"{value}"')
        return decoded
    return value


def json_text(value: object) -> str:
    """Return ``value`` as compact JSON text."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def cell_value(raw: str, *, json_cell: bool) -> str:
    """Return the text of a raw cell, decoding JSON when needed."""
    if not raw:
        return ""
    if not json_cell:
        return unescape(raw)
    value = json.loads(raw)
    return value if isinstance(value, str) else ""


def read_raw_records(
    path: Path, file: str, table: str, summary: dict[str, Any]
) -> Iterator[Record]:
    """Read JSONL objects or legacy TSV rows into Stage 00b cells."""
    with path.open(encoding="utf-8") as handle:
        if path.suffix == ".jsonl":
            structured = set(summary["json_columns"])
            defaults = dict.fromkeys(summary["columns"], "")
            for number, line in enumerate(handle, start=1):
                values = json.loads(line)
                cells = defaults.copy()
                for key, value in values.items():
                    cells[key] = (
                        json_text(value)
                        if key in structured
                        else escape(str(value))
                    )
                if file.endswith(".useg") and "annotation_json" in values:
                    annotation = values["annotation_json"]
                    cells["annotation_json"] = escape(
                        annotation
                        if isinstance(annotation, str)
                        else json.dumps(annotation, ensure_ascii=False)
                    )
                yield Record(file, table, number, cells)
        else:
            header = split_tsv_line(next(handle))
            for number, line in enumerate(handle, start=1):
                cells = dict(zip(header, split_tsv_line(line), strict=True))
                yield Record(file, table, number, cells)


def native_names(columns: Sequence[str]) -> tuple[str, ...]:
    """Return the native column names, renaming those that clash."""
    return tuple(
        f"raw_{name}" if name in BASE_COLUMNS else name or "raw_unnamed_column"
        for name in columns
    )


def cells(record: Record, columns: Sequence[str]) -> tuple[str, ...]:
    """Return the cells of ``record`` for ``columns``."""
    return tuple(record.cells.get(name, "") for name in columns)


def native_words(
    source: RawSource,
    out: WordTable,
    *,
    fields: tuple[str, ...],
    table: str = "records",
    lists: tuple[str, ...] = (),
) -> None:
    """Export the words of the ``fields`` and ``lists`` of a table."""
    columns = source.columns(table)
    out.start(native_names(columns))
    for record in source.records(table):
        values = cells(record, columns)
        json_cells = record.file.endswith(
            (".json", ".jsonl", ".jsonl.gz", ".parquet")
        )
        emitted = False
        for field in fields:
            word = cell_value(
                record.cells.get(field, ""), json_cell=json_cells
            )
            words = re.split(r"[/,;]", word) if field in lists else [word]
            for value in words:
                # Separators belong to the source's list syntax.
                item = value.strip() if field in lists else value
                if item and (field not in lists or item != "-"):
                    out.write(item, record, field, values)
                    emitted = True
        if not emitted:
            out.write("", record, fields[0], values)


def token_words(
    source: RawSource, out: WordTable, *, field: str, json_cells: bool
) -> None:
    """Export the tokens of the text in ``field``."""
    columns = tuple(
        name for name in source.columns("records") if name != field
    )
    out.start(("token_index", "start", "end", *native_names(columns)))
    for record in source.records("records"):
        text = cell_value(record.cells.get(field, ""), json_cell=json_cells)
        metadata = cells(record, columns)
        for index, match in enumerate(TOKEN.finditer(text), start=1):
            out.write(
                match.group(),
                record,
                field,
                (str(index), str(match.start()), str(match.end()), *metadata),
            )
