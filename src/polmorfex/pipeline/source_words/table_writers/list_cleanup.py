"""Filtering and deduplication of template and list cells."""

import json
from dataclasses import dataclass, field
from hashlib import blake2b
from typing import TYPE_CHECKING

from polmorfex.pipeline.etymology_cleanup import (
    clean_etymology_row,
    strip_ety_template_args,
)
from polmorfex.pipeline.form_cleanup import (
    deduplicate_row_lists,
    filter_template_group,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )


if TYPE_CHECKING:
    from polmorfex.pipeline.form_cleanup import TemplateFilterRule


@dataclass(slots=True)
class ListCleanup:
    """Template filtering, list deduplication, and duplicate rows."""

    columns: list[str]
    layout: ColumnLayout
    template_filters: tuple[TemplateFilterRule, ...]
    dedup_groups: dict[str, tuple[str, ...]]
    dedup_removed: dict[tuple[str, str], int] = field(default_factory=dict)
    dedup_affected: dict[tuple[str, str], int] = field(default_factory=dict)
    tmpl_filtered_removed: dict[tuple[str, str], int] = field(
        default_factory=dict
    )
    tmpl_filtered_affected: dict[tuple[str, str], int] = field(
        default_factory=dict
    )
    seen_rows: dict[str, set[bytes]] = field(default_factory=dict)
    dropped_dup_rows: dict[str, int] = field(default_factory=dict)

    def is_duplicate_row(self, part: str, row: Mapping[str, str]) -> bool:
        """Return whether an identical row was seen for ``part``.

        Only 128-bit digests are kept, as the rows of a dictionary of
        forms take gigabytes. Cells are escaped, so they have no tabs.
        """
        line = "\t".join([row[col] for col in self.columns])
        sig = blake2b(line.encode(), digest_size=16).digest()
        seen = self.seen_rows.setdefault(part, set())
        if sig in seen:
            self.dropped_dup_rows[part] = (
                self.dropped_dup_rows.get(part, 0) + 1
            )
            return True
        seen.add(sig)
        return False

    def clean_etymology_active(
        self, part: str, row: dict[str, str]
    ) -> dict[str, str]:
        """Clean etymology args and count collapsed duplicates."""
        before_names = row.get("etymology_templates.name", "")
        before_count = len(json.loads(before_names)) if before_names else 0
        updated, _, _ = clean_etymology_row(row)
        after_names = updated.get("etymology_templates.name", "")
        after_count = len(json.loads(after_names)) if after_names else 0
        if removed_dups := before_count - after_count:
            dkey = (part, "etymology_templates")
            self.dedup_removed[dkey] = (
                self.dedup_removed.get(dkey, 0) + removed_dups
            )
            self.dedup_affected[dkey] = self.dedup_affected.get(dkey, 0) + 1
        return strip_ety_template_args(updated)

    def filter_templates(
        self, part: str, row: dict[str, str], part_cols: set[str]
    ) -> dict[str, str]:
        """Remove auxiliary templates across synchronized columns."""
        updated = row
        for rule in self.template_filters:
            if not set(rule.columns) <= part_cols:
                continue
            updated, removed = filter_template_group(updated, rule)
            if removed:
                key = (part, rule.group)
                self.tmpl_filtered_removed[key] = (
                    self.tmpl_filtered_removed.get(key, 0) + removed
                )
                self.tmpl_filtered_affected[key] = (
                    self.tmpl_filtered_affected.get(key, 0) + 1
                )
        return updated

    def deduplicate_lists(
        self, part: str, row: dict[str, str], part_cols: set[str]
    ) -> dict[str, str]:
        """Deduplicate configured list groups in ``part_cols``."""
        available = self.layout.dedup_available_cols(part, part_cols)
        active_groups = {
            group: cols
            for group, cols in self.dedup_groups.items()
            if set(cols) <= available
            and not (
                self.layout.clean_etymology and group == "etymology_templates"
            )
        }
        if not active_groups:
            return row
        updated, removed = deduplicate_row_lists(row, active_groups)
        for group, count in removed.items():
            key = (part, group)
            self.dedup_removed[key] = self.dedup_removed.get(key, 0) + count
            self.dedup_affected[key] = self.dedup_affected.get(key, 0) + 1
        return updated
