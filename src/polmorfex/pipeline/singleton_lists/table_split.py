"""Table-split rules for Stage 00b singleton-list unwrapping."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.pipeline.form_cleanup.functions import filter_template_group
from polmorfex.pipeline.singleton_lists.functions import (
    cell_has_value,
    only_alternatives,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from polmorfex.pipeline.form_cleanup import TemplateFilterRule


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
    # Templates which are dropped later, so they do not count here if
    # the row holds the ``(column, cell)`` of ``ignored_if``.
    ignored_templates: TemplateFilterRule | None = None
    ignored_if: tuple[str, str] = ("", "")

    def matches(self, row: Mapping[str, str]) -> bool:
        """Return whether ``row`` belongs to this sub-table."""
        column, cell = self.ignored_if
        if self.ignored_templates and row.get(column) == cell:
            row, _ = filter_template_group(row, self.ignored_templates)

        if not cell_has_value(row.get(self.required_column, "")):
            return False
        allowed = (
            self.alternative_columns
            if self.alternative_columns and only_alternatives(row)
            else ()
        )
        if any(
            row.get(col, "")
            for col in self.empty_columns
            if col not in allowed
        ):
            return False
        return all(row.get(col, "") == val for col, val in self.exact_values)
