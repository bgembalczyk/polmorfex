"""Constants of the deferred-source-rows package."""

from typing import Final

DEFERRED_ITEMS_KEY: Final = "deferred_items"
ITEMS_TABLE: Final = "records_items"
ITEMS_COLUMNS: Final[tuple[str, ...]] = (
    "record_row",
    "item",
    "value",
    "defer_reason",
    "defer_columns",
)

__all__ = [
    "DEFERRED_ITEMS_KEY",
    "ITEMS_COLUMNS",
    "ITEMS_TABLE",
]
