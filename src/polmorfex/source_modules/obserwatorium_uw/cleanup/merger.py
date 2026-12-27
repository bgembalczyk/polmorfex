"""Merging cleaned UW rows into the sidecar tables."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import json_text, read_tsv_batches_arrow, str_column
from polmorfex.pipeline.constants import DROPPED_COLUMNS_KEY
from polmorfex.pipeline.form_cleanup import resolve_dictionary_path

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path


from polmorfex.source_modules.obserwatorium_uw.cleanup.constants import (
    _MOVED_COLUMNS,
    _REDIRECT_COLUMNS,
    ENTRY_LEVEL,
    ENTRY_REFERENCES,
    EXAMPLES_TABLE,
    REFERENCES_TABLE,
    SENSE_EXAMPLES,
    SENSE_LEVEL,
    SENSE_REFERENCES,
    SENSE_VARIANTS,
    UW_JSON_COLUMNS,
    UW_KEY,
    UW_TABLE_COLUMNS,
    VARIANTS_TABLE,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.text import _value


def uw_metadata(
    columns: Sequence[str], tables: Mapping[str, dict[str, Any]]
) -> dict[str, Any]:
    """Describe how to read a cleaned table back."""
    if "target" in columns:
        return {
            "restored_columns": list(_REDIRECT_COLUMNS),
            "replaced_columns": [
                name for names in _REDIRECT_COLUMNS.values() for name in names
            ],
        }
    for name, entry in tables.items():
        entry["columns"] = list(UW_TABLE_COLUMNS[name])
        entry["json_columns"] = [
            column
            for column in UW_TABLE_COLUMNS[name]
            if column in UW_JSON_COLUMNS
        ]
        entry["key_column"] = "record_row"
    return {"restored_columns": list(_MOVED_COLUMNS), "tables": dict(tables)}


def _decoded(column: str, cell: str) -> str:
    """Decode the cell of a long table."""
    return (
        str(json.loads(cell)) if cell and column in UW_JSON_COLUMNS else cell
    )


def _read_long(
    path: Path, columns: Sequence[str], dropped: Mapping[str, str]
) -> dict[int, list[dict[str, str]]]:
    """Read a long table, grouped by its ``record_row``.

    ``dropped`` names the columns left out of the file, with their cell.
    """
    stored = [name for name in columns if name not in dropped]
    rows: dict[int, list[dict[str, str]]] = {}
    for batch in read_tsv_batches_arrow(path, stored):
        for values in zip(
            *(str_column(batch, name) for name in stored), strict=True
        ):
            cells = {**dropped, **dict(zip(stored, values, strict=True))}
            item = {name: _decoded(name, cells[name]) for name in columns}
            rows.setdefault(int(item.pop("record_row")), []).append(item)
    return rows


class UwMerger:
    """Give the cells of a cleaned table back as lists of values."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Load the long tables named by the summary."""
        meta: Mapping[str, Any] | None = summary.get(UW_KEY)
        self.active = meta is not None
        self._redirect = bool(meta and meta.get("replaced_columns"))
        self._tables = {
            name: _read_long(
                resolve_dictionary_path(
                    table_path, str(summary["path"]), str(entry["path"])
                ),
                UW_TABLE_COLUMNS[name],
                entry.get(DROPPED_COLUMNS_KEY, {}),
            )
            for name, entry in (meta or {}).get("tables", {}).items()
        }

    @classmethod
    def column_changes(
        cls, summary: Mapping[str, Any]
    ) -> tuple[Sequence[str], Sequence[str]]:
        """Return the restored and replaced columns of the table."""
        meta = summary.get(UW_KEY) or {}
        return (
            tuple(meta.get("restored_columns", ())),
            tuple(meta.get("replaced_columns", ())),
        )

    def merge_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Restore the cells of the 1-based ``row_num``."""
        if not self.active:
            return
        if self._redirect:
            target = {
                "target": _value(cells, "target"),
                "target_homonym": cells.pop("target_homonym", ""),
            }
            cells.pop("target", None)
            cells[ENTRY_REFERENCES] = json_text([target])
            return
        references = self._tables.get(REFERENCES_TABLE, {}).get(row_num, [])
        for level, column in (
            (ENTRY_LEVEL, ENTRY_REFERENCES),
            (SENSE_LEVEL, SENSE_REFERENCES),
        ):
            items = [item for item in references if item["level"] == level]
            cells[column] = json_text(items) if items else ""
        variants = self._tables.get(VARIANTS_TABLE, {}).get(row_num, [])
        cells[SENSE_VARIANTS] = json_text(variants) if variants else ""
        examples = self._tables.get(EXAMPLES_TABLE, {}).get(row_num, [])
        cells[SENSE_EXAMPLES] = (
            json_text([item["text"] for item in examples]) if examples else ""
        )
