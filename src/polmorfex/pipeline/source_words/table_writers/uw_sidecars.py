"""UW sidecar tables of the ``source_words`` stage."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.obserwatorium_uw_cleanup import (
    UW_JSON_COLUMNS,
    UW_KEY,
    UW_REDIRECTS_PART,
    UW_TABLE_COLUMNS,
    uw_metadata,
    uw_record_row,
    uw_redirect_row,
)

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter
    from polmorfex.pipeline.source_words.table_writers import (
        pl_cleanup_writers,
    )
    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


@dataclass(slots=True)
class UwSidecars:
    """UW sidecar writers and their summary metadata."""

    files: TableFiles
    layout: ColumnLayout
    pl_cleanup: pl_cleanup_writers.PlCleanup
    uw_writers: dict[str, dict[str, TableTsvWriter]] = field(
        default_factory=dict
    )

    def clean_uw(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> dict[str, str]:
        """Resolve UW references; write long and deferred tables."""
        record_row, row = record
        if self.layout.uw_index is None:
            return row
        if location[0] == UW_REDIRECTS_PART:
            cells, items = uw_redirect_row(row, self.layout.uw_index)
            tables: dict[str, list[tuple[str, ...]]] = {}
        else:
            cells, tables, items = uw_record_row(row, self.layout.uw_index)
            if self.layout.uw_listed is not None:
                tables, listed = self.layout.uw_listed.narrow(tables)
                items = [*items, *listed]
        if items:
            self.pl_cleanup.write_pl_deferred(
                stack, location, (record_row, items), sampling
            )
        for name, rows in tables.items():
            writer = self.files.sidecar_writer(
                stack,
                self.uw_writers.setdefault(name, {}),
                location,
                (name, UW_TABLE_COLUMNS[name]),
            )
            for values in rows:
                self.files.write_row(
                    writer, (str(record_row), *values), sampling
                )
        return cells

    def apply_uw_metadata(self, summary: dict[str, Any], part: str) -> None:
        """Attach the UW long tables and how to read them back."""
        if self.layout.uw_index is None:
            return
        columns = summary["columns"]
        summary["json_columns"] = [
            *summary["json_columns"],
            *(
                name
                for name in columns
                if name in UW_JSON_COLUMNS
                and name not in summary["json_columns"]
            ),
        ]
        summary[UW_KEY] = uw_metadata(
            columns,
            {
                name: writers[part].summary(self.files.root)
                for name, writers in self.uw_writers.items()
                if part in writers
            },
        )
