"""Cell cleanup of scalar, JSON, and PL cells in rows."""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    escape,
)
from polmorfex.pipeline.conditional_defaults import (
    ConditionalDefault,
    encode_defaults,
)
from polmorfex.pipeline.pl_compaction import compact_pl_cells
from polmorfex.pipeline.singleton_lists import (
    EMPTY_LIST_COLUMNS,
    EMPTY_NULL_COLUMNS,
    CompactSenseIndexSpec,
)

if TYPE_CHECKING:
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


@dataclass(slots=True)
class CellCleanup:
    """Cleanup of cell values in the rows of one table."""

    files: TableFiles
    compact_bools: tuple[str, ...]
    unquoted_json: tuple[str, ...]
    conditional_defaults: tuple[ConditionalDefault, ...]
    compact_sense_index: CompactSenseIndexSpec | None
    clean_pl_forms: bool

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
