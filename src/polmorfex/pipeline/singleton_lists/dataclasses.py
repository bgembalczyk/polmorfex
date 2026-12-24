"""Dataclasses for Stage 00b singleton-list unwrapping."""

import json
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
class DerivedPrefixSpec:
    """Column derived from ``source.split(separator)[0]``."""

    source: str
    separator: str = ":"


@dataclass(frozen=True, slots=True)
class DerivedTemplateSpec:
    """Column equal to ``f"{prefix}{row[source]}"``."""

    source: str
    prefix: str


@dataclass(frozen=True, slots=True)
class CompactSenseIndexSpec:
    """Rule storing ``<N><suffix>`` sense indices as bare integers."""

    column: str = "senses.sense_index"
    default: str = "1.1"
    suffix: str = ".1"


def _only_alternatives(row: Mapping[str, str]) -> bool:
    """Return whether every form of ``row`` is a sourceless variant."""
    tags = json.loads(row.get("forms.tags") or "[]") or []
    sources = json.loads(row.get("forms.source") or "[]") or []
    return (
        bool(tags)
        and all("alternative" in (item or ()) for item in tags)
        and not any(sources)
    )


@dataclass(frozen=True, slots=True)
class TableSplit:
    """Rule routing matching active rows to a narrower sub-table."""

    table_name: str
    required_column: str
    empty_columns: tuple[str, ...] = ()
    exact_values: tuple[tuple[str, str], ...] = ()
    constant_columns: tuple[tuple[str, str], ...] = ()
    column_order: tuple[str, ...] = ()
    defer_values: tuple[tuple[str, str], ...] = ()
    defer_non_null_columns: tuple[str, ...] = ()
    alternative_columns: tuple[str, ...] = ()

    def matches(self, row: Mapping[str, str]) -> bool:
        """Return whether ``row`` belongs to this sub-table."""
        # Local import: functions.py imports TableSplit from this
        # module at module level (line 40), so a top-level import
        # would be circular. cell_has_value is used at runtime, so
        # it cannot move into the TYPE_CHECKING block either.
        from polmorfex.pipeline.singleton_lists.functions import (  # noqa: PLC0415
            cell_has_value,
        )

        if not cell_has_value(row.get(self.required_column, "")):
            return False
        allowed = (
            self.alternative_columns
            if self.alternative_columns and _only_alternatives(row)
            else ()
        )
        if any(
            row.get(col, "")
            for col in self.empty_columns
            if col not in allowed
        ):
            return False
        return all(row.get(col, "") == val for col, val in self.exact_values)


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
