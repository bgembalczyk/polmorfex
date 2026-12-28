"""Deferred-item writers of the ``source_words`` stage."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.constants import TSV_SUFFIX
from polmorfex.pipeline.item_deferral import (
    DEFERRED_ITEMS_KEY,
    ITEMS_TABLE,
    DeferredItem,
)
from polmorfex.pipeline.kaikki_deferral import (
    DEFERRED_ELEMENT_JSON_COLUMNS,
    DEFERRED_ELEMENTS_KEY,
)
from polmorfex.pipeline.kaikki_en_cleanup import KAIKKI_EN_SOURCE
from polmorfex.pipeline.pl_cleanup import PL_DEFERRED_KEY, PlDeferred
from polmorfex.pipeline.singleton_lists import DEFERRED_DIRNAME
from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter
from polmorfex.pipeline.source_words.table_writers.functions import (
    item_columns,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.kaikki_deferral import DeferredCells
    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


@dataclass(slots=True)
class DeferredItems:
    """Deferred tables of broken items and their summary metadata."""

    files: TableFiles
    layout: ColumnLayout
    writers: dict[tuple[str, str], TableTsvWriter] = field(
        default_factory=dict
    )
    reasons: dict[tuple[str, str], dict[str, int]] = field(
        default_factory=dict
    )

    def write(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[
            int, Sequence[PlDeferred | DeferredItem | DeferredCells]
        ],
        sampling: tuple[bool, str],
    ) -> None:
        """Stream broken items to their deferred TSVs."""
        part, active_target = location
        record_row, items = payload
        for item in items:
            key = (part, item.table)
            if key not in self.writers:
                fname = self.layout.sidecar_name(
                    part, f"{item.table}{TSV_SUFFIX}"
                )
                target = (
                    self.files.root
                    / DEFERRED_DIRNAME
                    / active_target.relative_to(self.files.root).with_name(
                        fname
                    )
                )
                self.writers[key] = TableTsvWriter.open(
                    stack, target, item_columns(part, item.table)
                )
            self.files.write_row(
                self.writers[key], item.to_cells(record_row), sampling
            )
            reasons = self.reasons.setdefault(key, {})
            reasons[item.reason] = reasons.get(item.reason, 0) + 1

    def apply_metadata(self, summary: dict[str, Any], part: str) -> None:
        """Attach metadata of the tables of deferred items."""
        entries: dict[str, Any] = {}
        for (owner, table), writer in sorted(self.writers.items()):
            if owner != part:
                continue
            entry = writer.summary(self.files.root)
            columns = item_columns(part, table)
            entry["columns"] = columns
            # The listed items hold no JSON values.
            entry["json_columns"] = list(
                DEFERRED_ELEMENT_JSON_COLUMNS.get(
                    table, [] if table == ITEMS_TABLE else columns[1:-2]
                )
            )
            entry["reasons"] = dict(sorted(self.reasons[owner, table].items()))
            entries[table] = entry
        if items := entries.pop(ITEMS_TABLE, None):
            summary[DEFERRED_ITEMS_KEY] = items
        if entries:
            key = (
                DEFERRED_ELEMENTS_KEY
                if self.files.source == KAIKKI_EN_SOURCE
                else PL_DEFERRED_KEY
            )
            summary[key] = entries
