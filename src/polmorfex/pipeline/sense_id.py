"""Split and restore hyphen-delimited Kaikki ``senses.id`` columns."""

import json
import re
from typing import TYPE_CHECKING, Any, cast

from polmorfex.pipeline.singleton_lists import json_text

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    import pyarrow as pa

SENSE_ID_COLUMN = "senses.id"
SPLIT_ID_COLUMNS_KEY = "split_id_columns"
SENSE_ID_SEPARATOR = "-"
SENSE_ID_COLUMNS: tuple[str, ...] = (
    "senses.id.edition",
    "senses.id.word",
    "senses.id.lang",
    "senses.id.pos",
    "senses.id.hash",
)
SPLIT_ID_SOURCES = frozenset({"kaikki_enwiktionary"})

# Wiktextract sense IDs join 5 fields with "-"; both the word and the
# 8-character base64-like hash may contain literal hyphens.
_SENSE_ID_RE = re.compile(
    r"^([a-z]+)-(.+)-([a-z]+)-([a-z]+)-([A-Za-z0-9~-]{8})$"
)


def split_id_columns_for(
    source: str, columns: Sequence[str]
) -> dict[str, tuple[str, ...]]:
    """Return ``{source_col: part_cols}`` rules for ``source``."""
    if source in SPLIT_ID_SOURCES and SENSE_ID_COLUMN in columns:
        return {SENSE_ID_COLUMN: SENSE_ID_COLUMNS}
    return {}


def split_sense_id_cell(cell: str) -> tuple[str, ...]:
    """Split a JSON-encoded ``senses.id`` cell into five JSON cells."""
    if not cell:
        return ("",) * len(SENSE_ID_COLUMNS)
    value = json.loads(cell)
    if value is None:
        return ("",) * len(SENSE_ID_COLUMNS)
    if not isinstance(value, str):
        msg = f"Expected string for {SENSE_ID_COLUMN}, got {value!r}"
        raise TypeError(msg)
    match = _SENSE_ID_RE.match(value)
    if match is None:
        msg = f"Unexpected {SENSE_ID_COLUMN} format: {value!r}"
        raise ValueError(msg)
    return tuple(json_text(part) for part in match.groups())


def expand_column_names(
    columns: Sequence[str], splits: Mapping[str, Sequence[str]]
) -> list[str]:
    """Replace each split column name with its component columns."""
    if not splits:
        return list(columns)
    expanded: list[str] = []
    for col in columns:
        if col in splits:
            expanded.extend(splits[col])
        else:
            expanded.append(col)
    return expanded


def expand_row_values(
    columns: Sequence[str],
    row: Mapping[str, str],
    splits: Mapping[str, Sequence[str]],
) -> tuple[str, ...]:
    """Extract row values in order, expanding split ID columns."""
    if not splits:
        return tuple(row[col] for col in columns)
    values: list[str] = []
    for col in columns:
        if col in splits:
            values.extend(split_sense_id_cell(row.get(col, "")))
        else:
            values.append(row[col])
    return tuple(values)


def split_id_metadata(
    columns: Sequence[str], splits: Mapping[str, Sequence[str]]
) -> dict[str, dict[str, Any]]:
    """Build ``split_id_columns`` SUMMARY metadata for ``columns``."""
    present = set(columns)
    return {
        col: {
            "columns": list(parts),
            "separator": SENSE_ID_SEPARATOR,
        }
        for col, parts in splits.items()
        if col in present
    }


def _join_json_parts(parts: Sequence[str], separator: str) -> str:
    """Rejoin JSON-encoded string parts into one JSON-encoded cell."""
    if not any(parts):
        return ""
    decoded = [str(json.loads(part)) for part in parts]
    return json_text(separator.join(decoded))


def restore_split_id_cells(
    cells: dict[str, str], meta: Mapping[str, Any]
) -> None:
    """Recombine split ID columns in ``cells`` in place."""
    for target, spec in meta.items():
        part_cols = tuple(str(col) for col in spec["columns"])
        separator = str(spec.get("separator", SENSE_ID_SEPARATOR))
        parts = [cells.pop(col, "") for col in part_cols]
        cells[target] = _join_json_parts(parts, separator)


def collapse_column_names(
    columns: Sequence[str], meta: Mapping[str, Any]
) -> list[str]:
    """Replace split part columns with their logical source column."""
    if not meta:
        return list(columns)
    first_to_target: dict[str, tuple[str, set[str]]] = {}
    all_parts: set[str] = set()
    for target, spec in meta.items():
        part_cols = [str(col) for col in spec["columns"]]
        part_set = set(part_cols)
        first_to_target[part_cols[0]] = (target, part_set)
        all_parts.update(part_set)
    collapsed: list[str] = []
    for col in columns:
        if col in first_to_target:
            collapsed.append(first_to_target[col][0])
        elif col not in all_parts:
            collapsed.append(col)
    return collapsed


def key_read_columns(
    key_col: str, key_meta: Mapping[str, Any] | None
) -> list[str]:
    """Return physical TSV columns needed to reconstruct ``key_col``."""
    if key_meta:
        return [str(col) for col in key_meta["columns"]]
    return [key_col]


def key_values_from_batch(
    batch: pa.RecordBatch,
    key_col: str,
    key_meta: Mapping[str, Any] | None,
) -> list[str]:
    """Read or rejoin logical key values from one PyArrow batch."""
    if not key_meta:
        return cast("list[str]", batch.column(key_col).to_pylist())
    part_cols = [str(col) for col in key_meta["columns"]]
    separator = str(key_meta.get("separator", SENSE_ID_SEPARATOR))
    columns = [
        cast("list[str]", batch.column(col).to_pylist()) for col in part_cols
    ]
    return [
        _join_json_parts(parts, separator)
        for parts in zip(*columns, strict=True)
    ]
