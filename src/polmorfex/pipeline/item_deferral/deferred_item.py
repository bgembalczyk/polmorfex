"""The item deferred out of a cell of a frozen source file."""

from dataclasses import dataclass

from polmorfex.pipeline.item_deferral.constants import ITEMS_TABLE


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


__all__ = ["DeferredItem"]
