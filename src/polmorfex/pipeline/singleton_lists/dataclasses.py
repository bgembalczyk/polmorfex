"""Dataclasses for Stage 00b singleton-list unwrapping."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.pipeline.singleton_lists.constants import SINGLETON_THRESHOLD

if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True, slots=True)
class ShapeConstantSpec:
    """Column sharing a template column's JSON list/null shape."""

    template_column: str
    leaf_value: str


@dataclass(frozen=True, slots=True)
class TableSplit:
    """Rule routing matching active rows to a narrower sub-table."""

    table_name: str
    required_column: str
    empty_columns: tuple[str, ...]
    constant_columns: tuple[tuple[str, str], ...] = ()
    column_order: tuple[str, ...] = ()

    def matches(self, row: Mapping[str, str]) -> bool:
        """Return whether ``row`` belongs to this sub-table."""
        # Local import: functions.py imports this module at module
        # level, so a top-level import would be circular.
        from polmorfex.pipeline.singleton_lists.functions import (  # noqa: PLC0415
            cell_has_value,
        )

        if not cell_has_value(row.get(self.required_column, "")):
            return False
        return not any(row.get(col, "") for col in self.empty_columns)


@dataclass(frozen=True, slots=True)
class ListColumnStats:
    """List-cardinality statistics for one JSON column."""

    empty_lists: int = 0
    single_lists: int = 0
    multi_lists: int = 0
    non_lists: int = 0
    element_types: frozenset[str] = frozenset()

    @property
    def non_empty_lists(self) -> int:
        """Return the count of non-empty lists."""
        return self.single_lists + self.multi_lists

    @property
    def multi_ratio(self) -> float:
        """Return multi-element share among non-empty lists."""
        total = self.non_empty_lists
        return self.multi_lists / total if total else 0.0

    @property
    def qualifies(self) -> bool:
        """Return whether the column meets the < 1% unwrapping rule."""
        return (
            self.non_lists == 0
            and self.non_empty_lists > 0
            and self.multi_ratio < SINGLETON_THRESHOLD
        )
