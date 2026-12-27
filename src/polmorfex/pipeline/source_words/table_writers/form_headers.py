"""Form table headers of the ``source_words`` stage."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.pipeline.form_headers import (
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
    """Table headers stripped from forms."""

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
        """Strip table headers from ``forms.*``."""
        del stack, sampling
        rule = self.form_header_rule
        if rule is None:
            return record[1]
        part = location[0]
        _, row = record
        updated, _, is_standard = extract_form_headers(row, rule)
        if is_standard:
            self.form_headers_standard[part] = (
                self.form_headers_standard.get(part, 0) + 1
            )
        return updated
