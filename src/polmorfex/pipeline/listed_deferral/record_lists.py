"""The conditions of one table, with its repeated values."""

from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.pipeline.constants import NO_HIT

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from polmorfex.pipeline.listed_deferral.condition import Condition
    from polmorfex.pipeline.types import Hit


@dataclass(slots=True)
class RecordLists:
    """The conditions of one table, with its repeated values.

    ``written`` gives the cells which the table would hold for a row
    and why its values are wrong, if they are.
    """

    conditions: tuple[Condition, ...]
    written: Callable[[dict[str, str]], tuple[Mapping[str, str], Hit]]
    repeated: dict[str, frozenset[str]] = field(default_factory=dict)

    def counts(self) -> bool:
        """Tell whether the rows must be counted before writing."""
        return any(item.test == "repeated" for item in self.conditions)

    def count(self, rows: Iterable[dict[str, str]]) -> None:
        """Find the values which more than one of ``rows`` has."""
        found: dict[str, Counter[str]] = {
            item.column: Counter()
            for item in self.conditions
            if item.test == "repeated"
        }
        for row in rows:
            cells, _ = self.written(row)
            for column, values in found.items():
                if cell := cells.get(column):
                    values[cell] += 1
        self.repeated = {
            column: frozenset(cell for cell, n in values.items() if n > 1)
            for column, values in found.items()
        }

    def hit(self, row: dict[str, str]) -> Hit:
        """Return why the record of ``row`` goes aside, if it does."""
        cells, wrong = self.written(row)
        if wrong[0]:
            return wrong
        for item in self.conditions:
            cell = cells.get(item.column)
            if cell is not None and item.holds(
                cell, self.repeated.get(item.column, frozenset())
            ):
                return item.reason, (item.column,)
        return NO_HIT
