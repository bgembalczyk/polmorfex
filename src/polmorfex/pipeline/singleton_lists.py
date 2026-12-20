"""Unwrapping of near-singleton JSON list columns in Stage 00b.

A Stage 00b JSON list column qualifies for unwrapping when the share of
multi-element lists among all non-empty lists in full source data is
strictly below 1% (``SINGLETON_THRESHOLD``).

For every qualifying column:
- rows with a multi-element list in at least one qualifying column are
  moved to ``deferred/`` with all original columns preserved and with
  ``defer_reason`` and ``defer_columns`` appended;
- remaining rows have the outer single-element list removed while
  preserving the JSON type of its sole element (empty lists ``[]`` and
  missing cells ``""`` keep their distinct representations).
"""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

DEFERRED_DIRNAME = "deferred"
UNWRAPPED_LISTS_KEY = "unwrapped_lists"
DEFER_REASON_COLUMN = "defer_reason"
DEFER_COLUMNS_COLUMN = "defer_columns"
DEFER_METADATA_COLUMNS = (DEFER_REASON_COLUMN, DEFER_COLUMNS_COLUMN)
MULTI_ELEMENT_REASON = "multi_element_list"
SINGLETON_THRESHOLD = 0.01

# Columns verified on full Stage 00b data to have < 1% multi-element
# lists among non-empty lists.
SINGLETON_LISTS: dict[str, tuple[str, ...]] = {
    "ccpl": ("lex.base", "lex.ctag"),
    "kaikki_enwiktionary": (
        "head_templates.name",
        "head_templates.args",
        "inflection_templates.name",
        "inflection_templates.args",
    ),
}


@dataclass(frozen=True, slots=True)
class ListColumnStats:
    """List-cardinality statistics for one JSON column."""

    empty_lists: int = 0
    single_lists: int = 0
    multi_lists: int = 0
    non_lists: int = 0
    element_types: frozenset[str] = frozenset()

    @property
    def non_empty_lists(self) -> int:
        """Return the count of non-empty lists."""
        return self.single_lists + self.multi_lists

    @property
    def multi_ratio(self) -> float:
        """Return multi-element share among non-empty lists."""
        total = self.non_empty_lists
        return self.multi_lists / total if total else 0.0

    @property
    def qualifies(self) -> bool:
        """Return whether the column meets the < 1% unwrapping rule."""
        return (
            self.non_lists == 0
            and self.non_empty_lists > 0
            and self.multi_ratio < SINGLETON_THRESHOLD
        )


def json_text(value: object) -> str:
    """Return ``value`` as compact JSON text."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def singleton_columns_for(
    source: str, columns: Sequence[str]
) -> tuple[str, ...]:
    """Return qualifying singleton-list columns in ``columns``."""
    configured = SINGLETON_LISTS.get(source, ())
    if not configured:
        return ()
    present = set(columns)
    return tuple(name for name in configured if name in present)


def unwrap_cell(cell: str) -> tuple[str, bool]:
    """Unwrap one JSON list cell.

    Returns ``(new_cell, is_multi)``. Missing cells (``""``) and empty
    lists (``"[]"``) stay unchanged; single-element lists lose the outer
    list while preserving the JSON type of their sole element; lists
    with two or more elements return the original cell with
    ``is_multi=True``.
    """
    if not cell:
        return "", False
    value = json.loads(cell)
    if not isinstance(value, list):
        msg = f"Expected a JSON list cell for unwrapping, got: {cell!r}"
        raise TypeError(msg)
    count = len(value)
    if count == 0:
        return "[]", False
    if count == 1:
        return json_text(value[0]), False
    return cell, True


def unwrap_row(
    row: Mapping[str, str], columns: Sequence[str]
) -> tuple[dict[str, str], tuple[str, ...]]:
    """Unwrap singleton-list ``columns`` of ``row`` or mark it deferred.

    When at least one qualifying column holds a multi-element list, the
    original row is returned untouched together with all triggering
    column names.
    """
    if not columns:
        return dict(row), ()
    unwrapped: dict[str, str] = {}
    multi: list[str] = []
    for column in columns:
        new_cell, is_multi = unwrap_cell(row[column])
        if is_multi:
            multi.append(column)
        else:
            unwrapped[column] = new_cell
    if multi:
        return dict(row), tuple(multi)
    return {**row, **unwrapped}, ()


def rewrap_cell(cell: str) -> str:
    """Restore a JSON list cell from its unwrapped representation."""
    if not cell or cell == "[]":
        return cell
    return f"[{cell}]"


def rewrap_cells(
    cells: Mapping[str, str], columns: Sequence[str]
) -> dict[str, str]:
    """Restore unwrapped singleton-list ``columns`` in ``cells``."""
    if not columns:
        return dict(cells)
    updated = dict(cells)
    for column in columns:
        if column in updated:
            updated[column] = rewrap_cell(updated[column])
    return updated
