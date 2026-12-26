"""The text-cleanup stats class of the text-cleanup package."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.text_cleanup.constants import (
    EMPTY_PLACEHOLDERS_KEY,
    TEXT_CLEANUP_KEY,
)

if TYPE_CHECKING:
    from polmorfex.pipeline.text_cleanup.text_cleanup_spec import (
        TextCleanupSpec,
    )


@dataclass(slots=True)
class TextCleanupStats:
    """Accumulated counters for Stage 00b text normalization."""

    placeholders_cleared: int = 0
    corrections_applied: int = 0
    leading_ellipsis_stripped: int = 0
    inner_ellipsis_stripped: int = 0
    zero_width_cleaned_cells: int = 0
    newlines_normalized_cells: int = 0
    stripped_values: dict[str, int] = field(default_factory=dict)
    indent_markers_stripped: int = 0

    def merge(self, other: TextCleanupStats) -> None:
        """Add counters from ``other`` into ``self``."""
        self.placeholders_cleared += other.placeholders_cleared
        self.corrections_applied += other.corrections_applied
        self.leading_ellipsis_stripped += other.leading_ellipsis_stripped
        self.inner_ellipsis_stripped += other.inner_ellipsis_stripped
        self.zero_width_cleaned_cells += other.zero_width_cleaned_cells
        self.newlines_normalized_cells += other.newlines_normalized_cells
        for key, count in other.stripped_values.items():
            self.stripped_values[key] = (
                self.stripped_values.get(key, 0) + count
            )
        self.indent_markers_stripped += other.indent_markers_stripped

    def apply_summary(
        self,
        summary: dict[str, Any],
        spec: TextCleanupSpec,
        part_cols: set[str],
    ) -> None:
        """Attach placeholder and text-cleanup metadata to summary."""
        ph_cols = [c for c in spec.placeholder_columns if c in part_cols]
        if spec.placeholder and ph_cols:
            summary[EMPTY_PLACEHOLDERS_KEY] = {
                "placeholder": spec.placeholder,
                "columns": ph_cols,
                "replaced_cells": self.placeholders_cleared,
            }
        entry: dict[str, Any] = {}
        if self.corrections_applied:
            entry["corrections_applied"] = self.corrections_applied
        if self.leading_ellipsis_stripped:
            entry["leading_ellipsis_stripped"] = self.leading_ellipsis_stripped
        if self.inner_ellipsis_stripped:
            entry["inner_ellipsis_stripped"] = self.inner_ellipsis_stripped
        if self.zero_width_cleaned_cells:
            entry["zero_width_cleaned_cells"] = self.zero_width_cleaned_cells
        if self.newlines_normalized_cells:
            entry["newlines_normalized_cells"] = self.newlines_normalized_cells
        if self.stripped_values:
            entry["stripped_values"] = dict(
                sorted(self.stripped_values.items())
            )
        if self.indent_markers_stripped:
            entry["indent_markers_stripped"] = self.indent_markers_stripped
        if entry:
            summary[TEXT_CLEANUP_KEY] = entry
