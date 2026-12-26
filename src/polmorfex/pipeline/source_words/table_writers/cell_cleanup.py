"""Cell cleanup of scalar, JSON, and PL cells in rows."""

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import (
    escape,
)
from polmorfex.pipeline.conditional_defaults import (
    ConditionalDefault,
    encode_defaults,
)
from polmorfex.pipeline.pl_compaction import compact_pl_cells
from polmorfex.pipeline.singleton_lists import (
    COMPACT_SENSE_INDEX_KEY,
    EMPTY_LIST_COLUMNS,
    EMPTY_LIST_COLUMNS_KEY,
    EMPTY_NULL_COLUMNS,
    EMPTY_NULL_COLUMNS_KEY,
    CompactSenseIndexSpec,
)
from polmorfex.pipeline.text_cleanup import (
    TextCleanupStats,
    clean_text_row,
)
from polmorfex.pipeline.token_cells import TOKEN_CELLS

if TYPE_CHECKING:
    from collections.abc import Mapping

    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )
    from polmorfex.pipeline.text_cleanup import TextCleanupSpec


@dataclass(slots=True)
class CellCleanup:
    """Cleanup of cell values in the rows of one table."""

    files: TableFiles
    compact_bools: tuple[str, ...]
    unquoted_json: tuple[str, ...]
    conditional_defaults: tuple[ConditionalDefault, ...]
    compact_sense_index: CompactSenseIndexSpec | None
    clean_pl_forms: bool
    layout: ColumnLayout
    json_columns: list[str]
    text_cleanup: TextCleanupSpec | None
    text_cleanup_stats: dict[str, TextCleanupStats] = field(
        default_factory=dict
    )

    def compact_scalars(
        self, row: dict[str, str], part_cols: set[str]
    ) -> None:
        """Compact boolean flags, JSON strings, and default values."""
        encode_defaults(self.conditional_defaults, row)
        for col in self.compact_bools:
            if col not in part_cols:
                continue
            val = row.get(col, "")
            if val == "false":
                row[col] = ""
            elif val == "true":
                row[col] = "1"
            elif val:
                msg = f"Expected boolean JSON cell in {col!r}, got {val!r}"
                raise ValueError(msg)
        for col in self.unquoted_json:
            if col not in part_cols:
                continue
            val = row.get(col, "")
            if not val:
                continue
            parsed = json.loads(val)
            if not isinstance(parsed, str):
                msg = f"Expected string JSON cell in {col!r}, got {parsed!r}"
                raise TypeError(msg)
            row[col] = escape(parsed)

    def compact_tokens(self, row: dict[str, str]) -> None:
        """Shorten the unquoted token cells which can be rebuilt."""
        token_cells = TOKEN_CELLS.get(self.files.source)
        if token_cells is not None and "lemmas" in row:
            token_cells.clean(row)

    def clear_null_cells(
        self, row: dict[str, str], part_cols: set[str]
    ) -> None:
        """Replace JSON ``"null"``/``"[]"`` with ``""`` per config."""
        for col in EMPTY_NULL_COLUMNS.get(self.files.source, ()):
            if col in part_cols and row.get(col) == "null":
                row[col] = ""
        for col in EMPTY_LIST_COLUMNS.get(self.files.source, ()):
            if col in part_cols and row.get(col) == "[]":
                row[col] = ""

    def compact_pl_cells(self, row: dict[str, str]) -> None:
        """Shorten the Kaikki PL cells that can be rebuilt."""
        if self.clean_pl_forms:
            compact_pl_cells(row)

    def compact_sense_index_cell(
        self, row: dict[str, str], part_cols: set[str]
    ) -> None:
        """Compact ``senses.sense_index`` when configured."""
        if (
            self.compact_sense_index
            and self.compact_sense_index.column in part_cols
        ):
            col = self.compact_sense_index.column
            row[col] = self.compact_sense_index.compact_cell(row.get(col, ""))

    def count_placeholders(
        self, active_part: str, row: Mapping[str, str], part_cols: list[str]
    ) -> None:
        """Count exact placeholder cells replaced in ``active_part``."""
        spec = self.text_cleanup
        if spec is None or not spec.placeholder:
            return
        ph_cols = set(spec.placeholder_columns) & set(part_cols)
        ph_count = sum(
            1 for col in ph_cols if row.get(col) == spec.placeholder
        )
        if ph_count:
            self.text_cleanup_stats.setdefault(
                active_part, TextCleanupStats()
            ).placeholders_cleared += ph_count

    def apply_text_cleanup(
        self, active_part: str, row: dict[str, str], part_cols: set[str]
    ) -> dict[str, str]:
        """Run configured text cleanup and accumulate stats."""
        if self.text_cleanup is None:
            return row
        comp_cols = {
            col
            for _, cols in self.layout.companions_for(active_part)
            for col in cols
        }
        updated, text_stats = clean_text_row(
            row,
            self.text_cleanup,
            part_cols | comp_cols,
            json_cols=set(self.json_columns),
        )
        self.text_cleanup_stats.setdefault(
            active_part, TextCleanupStats()
        ).merge(text_stats)
        return updated

    def apply_empty_and_compact_metadata(
        self, summary: dict[str, Any], part: str, part_cols_set: set[str]
    ) -> None:
        """Attach empty-cell, text-cleanup, and sense_index metadata."""
        part_empty_null = [
            c
            for c in EMPTY_NULL_COLUMNS.get(self.files.source, ())
            if c in part_cols_set
        ]
        if part_empty_null:
            summary[EMPTY_NULL_COLUMNS_KEY] = part_empty_null
        part_empty_list = [
            c
            for c in EMPTY_LIST_COLUMNS.get(self.files.source, ())
            if c in part_cols_set
        ]
        if part_empty_list:
            summary[EMPTY_LIST_COLUMNS_KEY] = part_empty_list
        if self.text_cleanup is not None:
            self.text_cleanup_stats.get(
                part, TextCleanupStats()
            ).apply_summary(summary, self.text_cleanup, part_cols_set)
        if (
            self.compact_sense_index
            and self.compact_sense_index.column in part_cols_set
        ):
            summary[COMPACT_SENSE_INDEX_KEY] = {
                "column": self.compact_sense_index.column,
                "default": self.compact_sense_index.default,
                "suffix": self.compact_sense_index.suffix,
            }
