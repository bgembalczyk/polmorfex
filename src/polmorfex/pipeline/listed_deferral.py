"""Defer whole records of a main table on the user's lists.

A condition reads a cell as Stage 00b would write it. A record with a
value known to be wrong goes aside for that reason, before any of the
conditions, which also take correct data.
"""

from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

type Hit = tuple[str, tuple[str, ...]]

NO_HIT: Hit = ("", ())


@dataclass(frozen=True, slots=True)
class Condition:
    """Defer a record whose ``column`` passes ``test``."""

    reason: str
    column: str
    test: Literal["filled", "empty", "repeated"] = "filled"

    def holds(self, cell: str, repeated: frozenset[str]) -> bool:
        """Tell whether ``cell`` meets the condition."""
        if self.test == "empty":
            return not cell
        return bool(cell) and (self.test == "filled" or cell in repeated)


# The conditions of a source, in the order which gives the reason. A
# table is only tested on the columns it has.
LISTED_CONDITIONS: SourceRegistry[tuple[Condition, ...]] = SourceRegistry(
    "LISTED_CONDITIONS"
)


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
