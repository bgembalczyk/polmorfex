"""Polish cleanup writers of the ``source_words`` stage."""

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.kaikki_deferral import REPEATED_TEXT_REASON
from polmorfex.pipeline.pl_cleanup import (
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
from polmorfex.pipeline.pl_cleanup.constants import PL_NO_TEXT_KEY

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.source_words.table_tsv_writer import (
        TableTsvWriter,
    )
    from polmorfex.pipeline.source_words.table_writers import deferred_items
    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


@dataclass(slots=True)
class PlCleanup:
    """Polish cleanup: stats, deferrals and etymology sidecars."""

    files: TableFiles
    layout: ColumnLayout
    clean_pl_forms: bool
    deferred: deferred_items.DeferredItems
    pl_form_stats: dict[str, PlFormCleanupStats] = field(default_factory=dict)
    pl_ety_writers: dict[str, TableTsvWriter] = field(default_factory=dict)
    pl_ety_rows: dict[str, int] = field(default_factory=dict)
    pl_no_text: dict[str, list[int]] = field(default_factory=dict)
    pl_ety_link_writers: dict[str, TableTsvWriter] = field(
        default_factory=dict
    )
    pl_ety_link_rows: dict[str, int] = field(default_factory=dict)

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
            self.deferred.write(stack, location, (record_row, items), sampling)
        return row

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
            self.deferred.write(
                stack, location, (record_row, [item]), sampling
            )
            text_cell = ""
        # A record with links and no row has the text they make, so the
        # rows without a text are listed in the summary.
        if link_rows and not text_cell:
            self.pl_no_text.setdefault(part, []).append(record_row)
        if text_cell and not is_derived_text(text_cell, link_rows):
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
        derived: dict[str, Any] = derived_text_summary()
        if rows := self.pl_no_text.get(part):
            derived[PL_NO_TEXT_KEY] = rows
        entry: dict[str, Any] = {
            "default_target_lang": PL_ETYMOLOGY_LINK_DEFAULT_LANG,
            PL_DERIVED_TEXT_KEY: derived,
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
