"""Metadata describing cleaned UW sidecar tables."""

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

from polmorfex.source_modules.obserwatorium_uw.cleanup.constants import (
    _MOVED_COLUMNS,
    _REDIRECT_COLUMNS,
    UW_JSON_COLUMNS,
    UW_TABLE_COLUMNS,
)


def uw_metadata(
    columns: Sequence[str], tables: Mapping[str, dict[str, Any]]
) -> dict[str, Any]:
    """Describe the sidecar tables of a cleaned table."""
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
