"""Per-source compaction of the rows of a Stage 00b table.

A source package registers here the compaction which stores only the
cells its table cannot derive; the readers rebuild the lifted cells
from the compacted ones.
"""

from typing import TYPE_CHECKING, Protocol

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from typing import ClassVar

COMPACT_FEATURES_KEY = "compacted_features"


class RowCompaction(Protocol):
    """Compact and restore the rows of one source's table."""

    columns: ClassVar[tuple[str, ...]]

    def compact(self, row: Mapping[str, str]) -> dict[str, str]:
        """Return the table cells of one unwrapped lifted row."""

    def restore(
        self, cells: Mapping[str, str], restored_columns: Sequence[str]
    ) -> dict[str, str]:
        """Return the ``restored_columns`` cells of one table row."""

    def deferral(
        self, row: Mapping[str, str], columns: Sequence[str]
    ) -> tuple[str, tuple[str, ...]]:
        """Return ``(reason, columns)`` if ``row`` fails compaction."""


ROW_COMPACTIONS: SourceRegistry[RowCompaction] = SourceRegistry(
    "ROW_COMPACTIONS"
)
