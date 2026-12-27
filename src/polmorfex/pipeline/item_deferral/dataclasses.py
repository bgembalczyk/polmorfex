"""Data types of the item-deferral package."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Mapping

    from polmorfex.pipeline.item_deferral.deferred_item import (
        DeferredItem,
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


class SplitBrokenItems(NamedTuple):
    """Row without its listed values and the deferred items."""

    row: dict[str, str]
    deferred: list[DeferredItem]


__all__ = [
    "BrokenItem",
    "ItemDeferralSpec",
    "SplitBrokenItems",
]
