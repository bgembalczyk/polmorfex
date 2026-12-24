"""Move listed broken values of single cells to ``deferred``.

For frozen source files: every value is named exactly, so no pattern
can catch a correct one.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from collections.abc import Mapping

DEFERRED_ITEMS_KEY = "deferred_items"
ITEMS_TABLE = "records_items"
ITEMS_COLUMNS: tuple[str, ...] = (
    "record_row",
    "item",
    "value",
    "defer_reason",
    "defer_columns",
)


@dataclass(frozen=True, slots=True)
class BrokenItem:
    """One value to defer, of the record with the given key."""

    key: str
    column: str
    value: str
    reason: str


@dataclass(frozen=True, slots=True)
class ItemDeferralSpec:
    """The broken values of one source.

    A column in ``separators`` holds a list; any other is one value.
    """

    key_column: str
    items: tuple[BrokenItem, ...]
    separators: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class DeferredItem:
    """One deferred value and its 1-based position in the list."""

    item: str
    value: str
    reason: str
    column: str
    table: str = ITEMS_TABLE

    def to_cells(self, record_row: int) -> tuple[str, ...]:
        """Format this item as a TSV row of the deferred table."""
        return (
            str(record_row),
            self.item,
            self.value,
            self.reason,
            self.column,
        )


ITEM_DEFERRAL_SPECS: SourceRegistry[ItemDeferralSpec] = SourceRegistry(
    "ITEM_DEFERRAL_SPECS",
    {},
)


def split_broken_items(
    row: Mapping[str, str], spec: ItemDeferralSpec
) -> tuple[dict[str, str], list[DeferredItem]]:
    """Return ``row`` without its listed values, and those values."""
    updated = dict(row)
    deferred: list[DeferredItem] = []
    key = row.get(spec.key_column, "")
    by_column: dict[str, dict[str, str]] = {}
    for item in spec.items:
        if item.key == key:
            by_column.setdefault(item.column, {})[item.value] = item.reason
    for column, broken in by_column.items():
        cell = row.get(column, "")
        separator = spec.separators.get(column)
        parts = cell.split(separator) if separator else [cell]
        if missing := broken.keys() - set(parts):
            msg = f"{key!r}: column {column!r} lacks {sorted(missing)}"
            raise ValueError(msg)
        deferred.extend(
            DeferredItem(
                str(position) if separator else "",
                part,
                broken[part],
                column,
            )
            for position, part in enumerate(parts, start=1)
            if part in broken
        )
        updated[column] = (separator or "").join(
            part for part in parts if part not in broken
        )
    return updated, deferred
