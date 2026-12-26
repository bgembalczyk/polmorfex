"""Polish cleanup writers of the ``source_words`` stage."""

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.constants import TSV_SUFFIX
from polmorfex.pipeline.item_deferral import (
    DEFERRED_ITEMS_KEY,
    ITEM_DEFERRAL_SPECS,
    ITEMS_COLUMNS,
    ITEMS_TABLE,
    DeferredItem,
    split_broken_items,
)
from polmorfex.pipeline.kaikki_deferral import (
    DEFERRED_ELEMENT_COLUMNS,
    DEFERRED_ELEMENT_JSON_COLUMNS,
    DEFERRED_ELEMENTS_KEY,
    REPEATED_TEXT_REASON,
)
from polmorfex.pipeline.kaikki_en_cleanup import (
    ALTERNATIVES_TABLE,
    KAIKKI_EN_SOURCE,
)
from polmorfex.pipeline.pl_cleanup import (
    PL_DEFERRED_COLUMNS,
    PL_DEFERRED_KEY,
    PL_DERIVED_TEXT_KEY,
    PL_ETYMOLOGY_COLUMNS,
    PL_ETYMOLOGY_JSON_COLUMNS,
    PL_ETYMOLOGY_KEY,
    PL_ETYMOLOGY_LINK_COLUMNS,
    PL_ETYMOLOGY_LINK_DEFAULT_LANG,
    PL_ETYMOLOGY_LINK_JSON_COLUMNS,
    PL_FORMS_CLEANUP_KEY,
    PlDeferred,
    PlFormCleanupStats,
    clean_pl_forms_row,
    derived_text_summary,
    encode_pl_etymology_links,
    is_derived_text,
    split_malformed_etymology,
    split_malformed_forms,
    split_malformed_gloss,
    split_pl_links,
)
from polmorfex.pipeline.singleton_lists import (
    DEFERRED_DIRNAME,
)
from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter
from polmorfex.pipeline.source_words.table_writers.paradigms import (
    Paradigms,
)
from polmorfex.pipeline.unisegments_cleanup import COMPACT_COLUMNS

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


_ITEM_TABLE_COLUMNS = {
    **PL_DEFERRED_COLUMNS,
    **DEFERRED_ELEMENT_COLUMNS,
    ITEMS_TABLE: ITEMS_COLUMNS,
}


def _item_columns(part: str, table: str) -> list[str]:
    """Return the header of a table of deferred items of ``part``."""
    columns = list(_ITEM_TABLE_COLUMNS[table])
    if table == ALTERNATIVES_TABLE:
        columns[0] = Paradigms.alternatives_key(part)
    return columns


@dataclass(slots=True)
class PlCleanup:
    """Polish cleanup: stats, deferrals and etymology sidecars."""

    files: TableFiles
    layout: ColumnLayout
    clean_pl_forms: bool
    pl_form_stats: dict[str, PlFormCleanupStats] = field(default_factory=dict)
    pl_ety_writers: dict[str, TableTsvWriter] = field(default_factory=dict)
    pl_ety_rows: dict[str, int] = field(default_factory=dict)
    pl_ety_link_writers: dict[str, TableTsvWriter] = field(
        default_factory=dict
    )
    pl_ety_link_rows: dict[str, int] = field(default_factory=dict)
    pl_deferred: dict[tuple[str, str], TableTsvWriter] = field(
        default_factory=dict
    )
    pl_deferred_reasons: dict[tuple[str, str], dict[str, int]] = field(
        default_factory=dict
    )

    def clean_forms(self, part: str, row: dict[str, str]) -> dict[str, str]:
        """Clean citation tags and split unambiguous form variants."""
        if not self.clean_pl_forms:
            return row
        updated, stats = clean_pl_forms_row(row)
        self.pl_form_stats.setdefault(part, PlFormCleanupStats()).merge(stats)
        return updated

    def defer_pl_items(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> dict[str, str]:
        """Move broken Kaikki PL forms, glosses and links aside."""
        record_row, row = record
        if not self.clean_pl_forms:
            return row
        row, forms = split_malformed_forms(row)
        row, glosses = split_malformed_gloss(row)
        links: list[PlDeferred] = []
        if self.layout.clean_pl_etymology:
            headword = str(json.loads(row.get("word", "") or '""'))
            cell, links = split_pl_links(
                row.get("etymology_links", ""),
                headword,
                listed=self.layout.listed is not None,
            )
            text, texts = split_malformed_etymology(
                row.get("etymology_texts", "")
            )
            row = {**row, "etymology_links": cell, "etymology_texts": text}
            links += texts
        if items := [*forms, *glosses, *links]:
            self.write_pl_deferred(
                stack, location, (record_row, items), sampling
            )
        return row

    def defer_listed_items(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> dict[str, str]:
        """Move the broken values listed for the source aside."""
        record_row, row = record
        if (spec := ITEM_DEFERRAL_SPECS.get(self.files.source)) is None:
            return row
        # Compacted rows have the listed columns only once compact.
        if self.layout.compacts() and tuple(row) != COMPACT_COLUMNS:
            return row
        row, items = split_broken_items(row, spec)
        if items:
            self.write_pl_deferred(
                stack, location, (record_row, items), sampling
            )
        return row

    def write_pl_deferred(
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
            if key not in self.pl_deferred:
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
                self.pl_deferred[key] = TableTsvWriter.open(
                    stack, target, _item_columns(part, item.table)
                )
            self.files.write_row(
                self.pl_deferred[key], item.to_cells(record_row), sampling
            )
            reasons = self.pl_deferred_reasons.setdefault(key, {})
            reasons[item.reason] = reasons.get(item.reason, 0) + 1

    def apply_pl_deferred_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach metadata of the tables of deferred items."""
        entries: dict[str, Any] = {}
        for (owner, table), writer in sorted(self.pl_deferred.items()):
            if owner != part:
                continue
            entry = writer.summary(self.files.root)
            columns = _item_columns(part, table)
            entry["columns"] = columns
            # The listed items hold no JSON values.
            entry["json_columns"] = list(
                DEFERRED_ELEMENT_JSON_COLUMNS.get(
                    table, [] if table == ITEMS_TABLE else columns[1:-2]
                )
            )
            entry["reasons"] = dict(
                sorted(self.pl_deferred_reasons[owner, table].items())
            )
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

    def write_pl_etymology(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> None:
        """Split Kaikki PL ``etymology_*`` columns into sparse TSVs."""
        if not self.layout.clean_pl_etymology:
            return
        part = location[0]
        record_row, row = record
        text_cell = row.get("etymology_texts", "")
        link_rows = encode_pl_etymology_links(row.get("etymology_links", ""))
        listed = self.layout.listed
        if (
            listed is not None
            and text_cell in listed.texts
            and not is_derived_text(text_cell, link_rows)
        ):
            item = PlDeferred(
                "etymology",
                (json.loads(text_cell),),
                REPEATED_TEXT_REASON,
                "etymology_texts",
            )
            self.write_pl_deferred(
                stack, location, (record_row, [item]), sampling
            )
            # With links, an empty row stays: no row means derived text.
            text_cell = ""
        # A record with links and no row has the text they make, so an
        # empty row stands for no text.
        if (text_cell or link_rows) and not is_derived_text(
            text_cell, link_rows
        ):
            writer = self.files.sidecar_writer(
                stack,
                self.pl_ety_writers,
                location,
                ("etymology", PL_ETYMOLOGY_COLUMNS),
            )
            self.pl_ety_rows[part] = self.pl_ety_rows.get(part, 0) + 1
            values = (str(record_row), text_cell)
            self.files.write_row(writer, values, sampling)
        if link_rows:
            lwriter = self.files.sidecar_writer(
                stack,
                self.pl_ety_link_writers,
                location,
                ("etymology_links", PL_ETYMOLOGY_LINK_COLUMNS),
            )
            self.pl_ety_link_rows[part] = (
                self.pl_ety_link_rows.get(part, 0) + 1
            )
            for link in link_rows:
                lvals = (str(record_row), *link)
                self.files.write_row(lwriter, lvals, sampling)

    def apply_pl_etymology_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach Kaikki PL form cleanup and etymology metadata."""
        if stats := self.pl_form_stats.get(part):
            summary[PL_FORMS_CLEANUP_KEY] = stats.to_summary()
        if not self.layout.clean_pl_etymology:
            return
        entry: dict[str, Any] = {
            "default_target_lang": PL_ETYMOLOGY_LINK_DEFAULT_LANG,
            PL_DERIVED_TEXT_KEY: derived_text_summary(),
        }
        if t_writer := self.pl_ety_writers.get(part):
            t_entry = t_writer.summary(self.files.root)
            t_entry["columns"] = list(PL_ETYMOLOGY_COLUMNS)
            t_entry["json_columns"] = list(PL_ETYMOLOGY_JSON_COLUMNS)
            t_entry["affected_rows"] = self.pl_ety_rows.get(part, 0)
            entry["texts_file"] = t_entry
        if l_writer := self.pl_ety_link_writers.get(part):
            l_entry = l_writer.summary(self.files.root)
            l_entry["columns"] = list(PL_ETYMOLOGY_LINK_COLUMNS)
            l_entry["json_columns"] = list(PL_ETYMOLOGY_LINK_JSON_COLUMNS)
            l_entry["affected_rows"] = self.pl_ety_link_rows.get(part, 0)
            entry["links_file"] = l_entry
        summary[PL_ETYMOLOGY_KEY] = entry
