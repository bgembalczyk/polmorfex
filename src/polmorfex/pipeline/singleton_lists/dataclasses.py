"""Dataclasses for Stage 00b singleton-list unwrapping."""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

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

    def compact_cell(self, cell: str) -> str:
        """Encode ``"1.1"`` as ``""`` and ``"<N>.1"`` as ``"<N>"``."""
        if not cell:
            return "-"
        if cell == "null":
            return cell
        value = json.loads(cell)
        if not isinstance(value, str) or not value.endswith(self.suffix):
            msg = f"Unexpected {self.column} value: {value!r}"
            raise ValueError(msg)
        if value == self.default:
            return ""
        stem = value.removesuffix(self.suffix)
        if not stem.isdigit():
            msg = f"Expected numeric prefix in {self.column}: {value!r}"
            raise ValueError(msg)
        return stem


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
