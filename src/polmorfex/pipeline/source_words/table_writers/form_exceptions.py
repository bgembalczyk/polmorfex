"""Form exceptions of the ``source_words`` stage."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.form_cleanup import (
    DERIVED_FORMS_SENSE_INDEX_KEY,
    DERIVED_FORMS_SOURCE_KEY,
    FORMS_SENSE_INDEX_EXCEPTION_COLUMNS,
    FORMS_SOURCE_EXCEPTION_COLUMNS,
    derived_forms_sense_index_summary,
    derived_forms_source_summary,
    extract_forms_sense_index_exception,
    extract_forms_source_exception,
)

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter
    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


@dataclass(slots=True)
class FormExceptions:
    """Exception writers for forms source and sense index."""

    files: TableFiles
    layout: ColumnLayout
    forms_source_exc_writers: dict[str, TableTsvWriter] = field(
        default_factory=dict,
    )
    forms_source_matched: dict[str, int] = field(default_factory=dict)
    forms_si_exc_writers: dict[str, TableTsvWriter] = field(
        default_factory=dict,
    )
    forms_si_matched: dict[str, int] = field(default_factory=dict)
    forms_si_replaced: dict[str, int] = field(default_factory=dict)

    def extract_forms_source(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> None:
        """Validate ``forms.source`` rule and record exception rows."""
        rule = self.layout.forms_source_rule
        if rule is None:
            return
        part = location[0]
        record_row, row = record
        exc_cell, matched = extract_forms_source_exception(row, rule)
        if matched:
            self.forms_source_matched[part] = (
                self.forms_source_matched.get(part, 0) + 1
            )
            return
        if exc_cell is None:
            return
        writer = self.files.sidecar_writer(
            stack,
            self.forms_source_exc_writers,
            location,
            (rule.exceptions_table, FORMS_SOURCE_EXCEPTION_COLUMNS),
        )
        values = (str(record_row), exc_cell)
        self.files.write_row(writer, values, sampling)

    def extract_forms_sense_index(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> None:
        """Validate ``forms.sense_index`` rule and log exceptions."""
        rule = self.layout.forms_sense_index_rule
        part = location[0]
        if rule is None or not self.layout.part_has_col(
            part, rule.target_column
        ):
            return
        record_row, row = record
        exc_cell, matched = extract_forms_sense_index_exception(row, rule)
        if matched:
            self.forms_si_matched[part] = (
                self.forms_si_matched.get(part, 0) + 1
            )
            if row[rule.target_column] != row[rule.source_column]:
                self.forms_si_replaced[part] = (
                    self.forms_si_replaced.get(part, 0) + 1
                )
            return
        if exc_cell is None:
            return
        writer = self.files.sidecar_writer(
            stack,
            self.forms_si_exc_writers,
            location,
            (rule.exceptions_table, FORMS_SENSE_INDEX_EXCEPTION_COLUMNS),
        )
        values = (str(record_row), exc_cell)
        self.files.write_row(writer, values, sampling)

    def apply_forms_source_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach ``forms.source`` derivation metadata."""
        if not (
            self.layout.forms_source_rule
            and self.layout.part_has_col(
                part, self.layout.forms_source_rule.source_column
            )
        ):
            return
        exc_entry: dict[str, Any] | None = None
        if exc_writer := self.forms_source_exc_writers.get(part):
            entry: dict[str, Any] = exc_writer.summary(self.files.root)
            entry["columns"] = list(FORMS_SOURCE_EXCEPTION_COLUMNS)
            entry["json_columns"] = [
                self.layout.forms_source_rule.source_column
            ]
            exc_entry = entry
        summary[DERIVED_FORMS_SOURCE_KEY] = derived_forms_source_summary(
            self.layout.forms_source_rule,
            self.forms_source_matched.get(part, 0),
            exc_entry,
        )

    def apply_forms_sense_index_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach ``forms.sense_index`` derivation metadata."""
        rule = self.layout.forms_sense_index_rule
        if not (rule and self.layout.part_has_col(part, rule.target_column)):
            return
        exc_entry: dict[str, Any] | None = None
        if exc_writer := self.forms_si_exc_writers.get(part):
            entry: dict[str, Any] = exc_writer.summary(self.files.root)
            entry["columns"] = list(FORMS_SENSE_INDEX_EXCEPTION_COLUMNS)
            entry["json_columns"] = [rule.target_column]
            exc_entry = entry
        summary[DERIVED_FORMS_SENSE_INDEX_KEY] = (
            derived_forms_sense_index_summary(
                rule,
                self.forms_si_matched.get(part, 0),
                exc_entry,
                self.forms_si_replaced.get(part, 0),
            )
        )
