"""Deferred form elements of the ``source_words`` stage."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.pipeline.constants import TSV_SUFFIX
from polmorfex.pipeline.form_cleanup import (
    DEFERRED_FORM_COLUMNS,
    DeferredFormRow,
    FormDeferralRule,
)
from polmorfex.pipeline.singleton_lists import (
    DEFERRED_DIRNAME,
)
from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


@dataclass(slots=True)
class DeferredForms:
    """Malformed form elements moved to deferred sidecar tables."""

    files: TableFiles
    layout: ColumnLayout
    deferred_forms: dict[str, TableTsvWriter] = field(default_factory=dict)
    deferred_forms_reasons: dict[str, dict[str, int]] = field(
        default_factory=dict
    )
    deferred_forms_rows: dict[str, int] = field(default_factory=dict)

    def writer(
        self,
        stack: ExitStack,
        part: str,
        active_target: Path,
        rule: FormDeferralRule,
    ) -> TableTsvWriter:
        """Return or open the deferred-forms TSV writer for ``part``."""
        if part not in self.deferred_forms:
            fname = self.layout.sidecar_name(
                part, f"{rule.table_name}{TSV_SUFFIX}"
            )
            deferred_target = (
                self.files.root
                / DEFERRED_DIRNAME
                / active_target.relative_to(self.files.root).with_name(fname)
            )
            self.deferred_forms[part] = TableTsvWriter.open(
                stack, deferred_target, list(DEFERRED_FORM_COLUMNS)
            )
        return self.deferred_forms[part]

    def write(
        self,
        writer: TableTsvWriter,
        part: str,
        record: tuple[int, dict[str, str], tuple[DeferredFormRow, ...]],
        sampling: tuple[bool, str],
    ) -> None:
        """Stream malformed form elements to the deferred-forms TSV."""
        record_row, row, items = record
        reasons = self.deferred_forms_reasons.setdefault(part, {})
        self.deferred_forms_rows[part] = (
            self.deferred_forms_rows.get(part, 0) + 1
        )
        for item in items:
            values = item.to_cells(record_row, row)
            self.files.write_row(writer, values, sampling)
            reasons[item.reason] = reasons.get(item.reason, 0) + 1
