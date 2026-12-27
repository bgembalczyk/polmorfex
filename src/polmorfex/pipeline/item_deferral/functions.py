"""Splitting of listed broken values out of source cells."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.item_deferral.dataclasses import SplitBrokenItems
from polmorfex.pipeline.item_deferral.deferred_item import DeferredItem

if TYPE_CHECKING:
    from collections.abc import Mapping

    from polmorfex.pipeline.item_deferral.dataclasses import (
        ItemDeferralSpec,
    )


def split_broken_items(
    row: Mapping[str, str], spec: ItemDeferralSpec
) -> SplitBrokenItems:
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
    return SplitBrokenItems(updated, deferred)


__all__ = ["split_broken_items"]
