"""Reading of raw records for the ``word_extraction`` stage."""

import json
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import escape, read_tsv_batches_arrow, read_tsv_header
from polmorfex.pipeline.form_cleanup import (
    expand_dictionary_cells,
    load_column_dictionaries,
)
from polmorfex.pipeline.lifted_tables import (
    join_cells,
    lifted_columns,
    original_columns,
)
from polmorfex.pipeline.lifted_tables.constants import LISTS_KEY
from polmorfex.pipeline.singleton_lists import (
    CONSTANT_COLUMNS_KEY,
    MAPPED_COLUMNS_KEY,
    SHAPE_CONSTANT_COLUMNS_KEY,
    UNIFORM_LISTS_KEY,
    UNWRAPPED_LIST_DEPTHS_KEY,
    UNWRAPPED_LISTS_KEY,
    UNWRAPPED_OBJECTS_KEY,
    expand_mapped_cells,
    expand_shape_constants,
    expand_uniform_cells,
    join_unwrapped_objects,
    rewrap_cells,
)
from polmorfex.pipeline.token_rows import RECORD, TokenRows
from polmorfex.pipeline.word_extraction.cells import json_text
from polmorfex.pipeline.word_extraction.dataclasses import Record

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


def _read_jsonl_records(
    path: Path, file: str, table: str, summary: dict[str, Any]
) -> Iterator[Record]:
    """Read Stage 00a JSONL rows as ``Record``s."""
    structured = set(summary["json_columns"])
    defaults = dict.fromkeys(summary["columns"], "")
    with path.open(encoding="utf-8") as handle:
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


def _read_tsv_records(
    path: Path, file: str, table: str, summary: dict[str, Any]
) -> Iterator[Record]:
    """Read Stage 00b TSV rows via PyArrow streaming CSV."""
    header = read_tsv_header(path)
    names = native_columns(summary)
    constants: dict[str, str] = summary.get(CONSTANT_COLUMNS_KEY, {})
    mapped_cols: dict[str, dict[str, Any]] = summary.get(
        MAPPED_COLUMNS_KEY, {}
    )
    shape_constants: dict[str, dict[str, str]] = summary.get(
        SHAPE_CONSTANT_COLUMNS_KEY, {}
    )
    dictionaries = load_column_dictionaries(path, summary)
    uniform_lists = tuple(summary.get(UNIFORM_LISTS_KEY, ()))
    joined = (
        bool(constants)
        or bool(mapped_cols)
        or bool(shape_constants)
        or bool(dictionaries)
        or bool(uniform_lists)
        or names != header
    )
    unwrapped = tuple(summary.get(UNWRAPPED_LISTS_KEY, ()))
    unwrapped_depths = summary.get(UNWRAPPED_LIST_DEPTHS_KEY, {})
    unwrapped_objs = summary.get(UNWRAPPED_OBJECTS_KEY, {})
    list_cols = summary.get(LISTS_KEY, {})
    rows = TokenRows.from_summary(summary)
    numbered = rows is not None and rows.numbered
    position = 0
    for batch in read_tsv_batches_arrow(path, header):
        columns = [
            cast("list[str]", batch.column(name).to_pylist())
            for name in header
        ]
        for values in zip(*columns, strict=True):
            position += 1
            cells = dict(zip(header, values, strict=True))
            if constants:
                cells.update(constants)
            if mapped_cols:
                cells = expand_mapped_cells(cells, mapped_cols)
            if dictionaries:
                cells = expand_dictionary_cells(cells, dictionaries)
            if unwrapped_objs:
                cells = join_unwrapped_objects(
                    cells, unwrapped_objs, list_cols
                )
            if unwrapped:
                cells = rewrap_cells(
                    cells, unwrapped, list_cols, unwrapped_depths
                )
            if shape_constants:
                cells = expand_shape_constants(cells, shape_constants)
            if uniform_lists:
                cells = expand_uniform_cells(cells, uniform_lists, list_cols)
            yield Record(
                file,
                table,
                int(cells[RECORD]) if numbered else position,
                join_cells(cells, names, summary) if joined else cells,
            )


def read_raw_records(
    path: Path, file: str, table: str, summary: dict[str, Any]
) -> Iterator[Record]:
    """Read the rows of a Stage 00a or 00b table as records."""
    if path.suffix == ".jsonl":
        yield from _read_jsonl_records(path, file, table, summary)
    else:
        yield from _read_tsv_records(path, file, table, summary)


def native_columns(summary: dict[str, Any]) -> list[str]:
    """Return the columns of the records of a Stage 00b table.

    The key columns of a lifted column are one column again. The rows
    of tokens keep their own columns, and are numbered by sentence if
    the table has the sentence number.
    """
    columns = [
        *summary["columns"],
        *summary.get(CONSTANT_COLUMNS_KEY, ()),
        *summary.get(MAPPED_COLUMNS_KEY, ()),
        *summary.get(SHAPE_CONSTANT_COLUMNS_KEY, ()),
    ]
    if TokenRows.from_summary(summary):
        return columns
    return original_columns(columns, lifted_columns(summary))
