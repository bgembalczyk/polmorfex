"""Native table extractors of the ``word_extraction`` stage.

These serve the sources without their own structure; the registry
reaches them through ``partial(native_words, ...)`` and
``partial(token_words, ...)``.
"""

import json
import re
from typing import TYPE_CHECKING

from polmorfex.pipeline.constants import (
    TOKEN_INDEX_COLUMN,
    TOKEN_RECORD_COLUMN,
)
from polmorfex.pipeline.word_extraction.cells import cell_value
from polmorfex.pipeline.word_extraction.constants import BASE_COLUMNS, TOKEN

if TYPE_CHECKING:
    from collections.abc import Sequence

    from polmorfex.pipeline.word_extraction.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.word_table import WordTable


def native_names(columns: Sequence[str]) -> tuple[str, ...]:
    """Return the native column names, renaming those that clash."""
    return tuple(
        f"raw_{name}" if name in BASE_COLUMNS else name or "raw_unnamed_column"
        for name in columns
    )


def native_words(
    source: RawSource,
    out: WordTable,
    *,
    fields: tuple[str, ...],
    tables: tuple[str, ...] = ("records",),
    lists: tuple[str, ...] = (),
) -> None:
    """Export the words of the ``fields`` and ``lists`` of table(s)."""
    active_tables = tuple(
        name
        for name in tables
        if any(name in ft for ft in source.files.values())
    )
    columns = tuple(
        dict.fromkeys(
            name for name in active_tables for name in source.columns(name)
        )
    )
    out.start(native_names(columns))
    for current in active_tables:
        for record in source.records(current):
            values = record.values_for(columns)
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
        metadata = record.values_for(columns)
        for index, match in enumerate(TOKEN.finditer(text), start=1):
            out.write(
                match.group(),
                record,
                field,
                (str(index), str(match.start()), str(match.end()), *metadata),
            )


def nkjp(source: RawSource, out: WordTable) -> None:
    """Export the tokens of the NKJP1M sentences, a row each."""
    columns = tuple(
        name
        for name in source.columns("records")
        if name not in {"tokens", TOKEN_RECORD_COLUMN, TOKEN_INDEX_COLUMN}
    )
    out.start((TOKEN_INDEX_COLUMN, *native_names(columns)))
    for record in source.records("records"):
        if record.cells[TOKEN_INDEX_COLUMN]:
            out.write(
                json.loads(record.cells["tokens"]),
                record,
                "tokens",
                (
                    record.cells[TOKEN_INDEX_COLUMN],
                    *record.values_for(columns),
                ),
            )
