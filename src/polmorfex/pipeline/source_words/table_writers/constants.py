"""Constants of the ``source_words`` table writers."""

from polmorfex.pipeline.item_deferral import ITEMS_COLUMNS, ITEMS_TABLE
from polmorfex.pipeline.kaikki_deferral import DEFERRED_ELEMENT_COLUMNS
from polmorfex.pipeline.pl_cleanup import PL_DEFERRED_COLUMNS

ITEM_TABLE_COLUMNS: dict[str, tuple[str, ...]] = {
    **PL_DEFERRED_COLUMNS,
    **DEFERRED_ELEMENT_COLUMNS,
    ITEMS_TABLE: ITEMS_COLUMNS,
}

__all__ = ["ITEM_TABLE_COLUMNS"]
