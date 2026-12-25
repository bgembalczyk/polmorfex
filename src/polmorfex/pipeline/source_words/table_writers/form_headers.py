"""Form table headers of the ``source_words`` stage."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.pipeline.form_headers import (
    FORM_HEADER_COLUMNS,
    FormHeaderRow,
    FormHeaderRule,
    extract_form_headers,
)

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


@dataclass(slots=True)
class FormHeaders:
    """Table headers stripped from forms and their exceptions."""

    files: TableFiles
    form_header_rule: FormHeaderRule | None
    form_headers: dict[str, TableTsvWriter] = field(default_factory=dict)
    form_headers_rows: dict[str, int] = field(default_factory=dict)
    form_headers_standard: dict[str, int] = field(default_factory=dict)

    def extract(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> dict[str, str]:
        """Strip table headers from ``forms.*`` and log exceptions."""
        rule = self.form_header_rule
        if rule is None:
            return record[1]
        part, active_target = location
        record_row, row = record
        updated, exceptions, is_standard = extract_form_headers(row, rule)
        if is_standard:
            self.form_headers_standard[part] = (
                self.form_headers_standard.get(part, 0) + 1
            )
            return updated
        if exceptions:
            self.write(
                stack,
                (part, active_target),
                (record_row, exceptions),
                sampling,
                rule,
            )
        return updated

    def write(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[int, tuple[FormHeaderRow, ...]],
        sampling: tuple[bool, str],
        rule: FormHeaderRule,
    ) -> None:
        """Stream non-standard headers to ``form_table_headers``."""
        part = location[0]
        record_row, items = payload
        writer = self.files.sidecar_writer(
            stack,
            self.form_headers,
            location,
            (rule.table_name, FORM_HEADER_COLUMNS),
        )
        self.form_headers_rows[part] = self.form_headers_rows.get(part, 0) + 1
        for item in items:
            values = item.to_cells(record_row)
            self.files.write_row(writer, values, sampling)
