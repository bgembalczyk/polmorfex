"""Derived heads of the ``source_words`` stage."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.constants import TSV_SUFFIX
from polmorfex.pipeline.form_cleanup import (
    ROW_KEY_COLUMNS,
)
from polmorfex.pipeline.inflected_cleanup import (
    DERIVED_HEAD_TEMPLATES_KEY,
    LEMMA_HEAD_COLUMNS,
    derived_head_summary,
    extract_inflected_head_templates,
    extract_lemma_head_args2,
)
from polmorfex.pipeline.sense_id import (
    SPLIT_ID_COLUMNS_KEY,
    expand_column_names,
    expand_row_values,
    split_id_metadata,
)
from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )
    from polmorfex.pipeline.source_words.table_writers.shared_cells import (
        SharedCells,
    )
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


@dataclass(slots=True)
class DerivedHeads:
    """Derived-head exception writers and match counters."""

    files: TableFiles
    layout: ColumnLayout
    shared: SharedCells
    head_exc_writers: dict[str, TableTsvWriter] = field(
        default_factory=dict,
    )
    head_matched: dict[str, int] = field(default_factory=dict)

    def extract_derived_heads(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> None:
        """Validate head templates and record args.2 exceptions."""
        part, active_target = location
        rule = self.layout.derived_head_rules.get(part)
        if rule is None:
            return
        record_row, row = record
        extract = (
            extract_lemma_head_args2
            if rule.columns == LEMMA_HEAD_COLUMNS
            else extract_inflected_head_templates
        )
        exc_cell, matched = extract(row)
        if matched:
            self.head_matched[part] = self.head_matched.get(part, 0) + 1
            return
        if exc_cell is None:
            msg = "Missing args.2 value for head-template exception"
            raise ValueError(msg)
        exc_cols = [rule.key_column, "head_templates.args.2"]
        if part not in self.head_exc_writers:
            target = active_target.with_name(
                f"{rule.exceptions_table}{TSV_SUFFIX}"
            )
            self.head_exc_writers[part] = TableTsvWriter.open(
                stack,
                target,
                expand_column_names(exc_cols, self.shared.split_ids),
            )
        writer = self.head_exc_writers[part]
        row_key = (
            str(record_row)
            if rule.key_column in ROW_KEY_COLUMNS
            else row.get(rule.key_column, "")
        )
        exc_row = {
            rule.key_column: row_key,
            "head_templates.args.2": exc_cell,
        }
        values = expand_row_values(exc_cols, exc_row, self.shared.split_ids)
        self.files.write_row(writer, values, sampling)

    def apply_head_metadata(self, summary: dict[str, Any], part: str) -> None:
        """Attach head-template reconstruction metadata."""
        rule = self.layout.derived_head_rules.get(part)
        if rule is None:
            return
        exc_entry: dict[str, Any] | None = None
        if exc_writer := self.head_exc_writers.get(part):
            entry: dict[str, Any] = exc_writer.summary(self.files.root)
            exc_cols = [rule.key_column, "head_templates.args.2"]
            exc_json = [c for c in exc_cols if c not in ROW_KEY_COLUMNS]
            entry["columns"] = expand_column_names(
                exc_cols, self.shared.split_ids
            )
            entry["json_columns"] = expand_column_names(
                exc_json, self.shared.split_ids
            )
            exc_split = split_id_metadata(exc_cols, self.shared.split_ids)
            if exc_split:
                entry[SPLIT_ID_COLUMNS_KEY] = exc_split
            exc_entry = entry
        summary[DERIVED_HEAD_TEMPLATES_KEY] = derived_head_summary(
            rule,
            self.head_matched.get(part, 0),
            exc_entry,
        )
