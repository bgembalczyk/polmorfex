"""Deferred-item class of the Kaikki PL cleanup package."""

from dataclasses import dataclass

from polmorfex.core.io import json_text


@dataclass(frozen=True, slots=True)
class PlDeferred:
    """One broken item moved from a Kaikki PL record to ``deferred``."""

    table: str
    values: tuple[object, ...]
    reason: str
    column: str

    def to_cells(self, record_row: int) -> tuple[str, ...]:
        """Format this item as a TSV row of its deferred table."""
        return (
            str(record_row),
            *(json_text(value) for value in self.values),
            self.reason,
            self.column,
        )
