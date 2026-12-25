"""Related collocation sidecars of the ``source_words`` stage."""

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import (
    json_text,
)
from polmorfex.pipeline.constants import TSV_SUFFIX
from polmorfex.pipeline.related_cleanup import (
    COLLOCATION_SEPARATOR,
    COLLOCATION_TEMPLATES_COLUMNS,
    COLLOCATION_TEMPLATES_JSON_COLUMNS,
    DEFERRED_RELATED_COLLOCATIONS_COLUMNS,
    DEFERRED_RELATED_COLLOCATIONS_JSON_COLUMNS,
    RELATED_COLLOCATIONS_COLUMNS,
    RELATED_COLLOCATIONS_JSON_COLUMNS,
    RelatedCollocationRow,
    collocation_deferral,
    collocation_pattern,
    collocation_template,
)
from polmorfex.pipeline.sense_coverage import decode_sense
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
class RelatedCollocations:
    """Related collocations: writers, templates and deferrals."""

    files: TableFiles
    layout: ColumnLayout
    related_colloc_writers: dict[str, TableTsvWriter] = field(
        default_factory=dict
    )
    colloc_template_writers: dict[str, TableTsvWriter] = field(
        default_factory=dict
    )
    colloc_template_ids: dict[str, dict[str, str]] = field(
        default_factory=dict
    )
    related_colloc_affected: dict[str, int] = field(default_factory=dict)
    related_colloc_items: dict[str, int] = field(default_factory=dict)
    related_colloc_deferred_writers: dict[str, TableTsvWriter] = field(
        default_factory=dict
    )
    related_colloc_deferred_reasons: dict[str, dict[str, int]] = field(
        default_factory=dict
    )
    related_colloc_deferred_by_cols: dict[str, dict[str, int]] = field(
        default_factory=dict
    )

    def write_related_collocations(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[int, dict[str, str], list[RelatedCollocationRow]],
        sampling: tuple[bool, str],
    ) -> None:
        """Write active and deferred collocation sidecar rows."""
        part, active_target = location
        record_row, row, collocations = payload
        row_sense = decode_sense(row.get("senses.sense_index", ""))
        active_items: list[RelatedCollocationRow] = []
        deferred_items: list[
            tuple[RelatedCollocationRow, str, tuple[str, ...]]
        ] = []
        for col_item in collocations:
            reason, defer_cols = collocation_deferral(col_item, row_sense)
            if defer_cols:
                deferred_items.append((col_item, reason, defer_cols))
            else:
                active_items.append(col_item)
        if active_items:
            col_writer = self.files.sidecar_writer(
                stack,
                self.related_colloc_writers,
                location,
                ("related_collocations", RELATED_COLLOCATIONS_COLUMNS),
            )
            self.related_colloc_affected[part] = (
                self.related_colloc_affected.get(part, 0) + 1
            )
            self.related_colloc_items[part] = self.related_colloc_items.get(
                part, 0
            ) + len(active_items)
            self.write_collocation_fragments(
                stack,
                location,
                (record_row, row, active_items),
                (col_writer, sampling),
            )
        if deferred_items:
            if part not in self.related_colloc_deferred_writers:
                fname = self.layout.sidecar_name(
                    part, f"related_collocations{TSV_SUFFIX}"
                )
                deferred_target = (
                    self.files.root
                    / DEFERRED_DIRNAME
                    / active_target.relative_to(self.files.root).with_name(
                        fname
                    )
                )
                self.related_colloc_deferred_writers[part] = (
                    TableTsvWriter.open(
                        stack,
                        deferred_target,
                        list(DEFERRED_RELATED_COLLOCATIONS_COLUMNS),
                    )
                )
            def_writer = self.related_colloc_deferred_writers[part]
            reasons = self.related_colloc_deferred_reasons.setdefault(part, {})
            by_cols = self.related_colloc_deferred_by_cols.setdefault(part, {})
            for col_item, reason, defer_cols in deferred_items:
                values = col_item.to_deferred_cells(
                    record_row, reason, defer_cols
                )
                self.files.write_row(def_writer, values, sampling)
                reasons[reason] = reasons.get(reason, 0) + 1
                cols_text = ",".join(defer_cols)
                by_cols[cols_text] = by_cols.get(cols_text, 0) + 1

    def write_collocation_fragments(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[int, dict[str, str], list[RelatedCollocationRow]],
        output: tuple[TableTsvWriter, tuple[bool, str]],
    ) -> None:
        """Write one template row per fragment of the collocations."""
        record_row, row, items = payload
        writer, sampling = output
        headword = str(json.loads(row.get("word", "") or '""'))
        forms = json.loads(row.get("forms.form", "") or "[]")
        pattern = collocation_pattern([headword, *map(str, forms)])
        for number, item in enumerate(items):
            if number:
                self.files.write_row(
                    writer, (str(record_row), "", ""), sampling
                )
            for fragment in item.text.split(COLLOCATION_SEPARATOR):
                template, form = collocation_template(
                    fragment, headword, pattern
                )
                template_id = self.intern_template(stack, location, template)
                values = (
                    str(record_row),
                    template_id,
                    json_text(form) if form else "",
                )
                self.files.write_row(writer, values, sampling)

    def intern_template(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        template: str,
    ) -> str:
        """Assign or return the ID of a collocation template."""
        part, active_target = location
        mapping = self.colloc_template_ids.setdefault(part, {})
        item_id = mapping.get(template)
        if item_id is not None:
            return item_id
        item_id = str(len(mapping) + 1)
        mapping[template] = item_id
        writer = self.files.sidecar_writer(
            stack,
            self.colloc_template_writers,
            (part, active_target),
            ("collocation_templates", COLLOCATION_TEMPLATES_COLUMNS),
        )
        pair = (item_id, json_text(template))
        writer.write_public(
            pair,
            self.files.public_row(writer, pair),
            sampled=True,
            key=item_id,
        )
        return item_id

    def collocations_entry(self, part: str) -> dict[str, Any]:
        """Describe the active and deferred collocation tables."""
        colloc_writer = self.related_colloc_writers.get(part)
        colloc_def_writer = self.related_colloc_deferred_writers.get(part)
        colloc_entry: dict[str, Any] = {}
        if colloc_writer is not None:
            colloc_entry.update(colloc_writer.summary(self.files.root))
            colloc_entry["columns"] = list(RELATED_COLLOCATIONS_COLUMNS)
            colloc_entry["json_columns"] = list(
                RELATED_COLLOCATIONS_JSON_COLUMNS
            )
            colloc_entry["affected_rows"] = self.related_colloc_affected.get(
                part, 0
            )
            colloc_entry["items"] = self.related_colloc_items.get(part, 0)
        if colloc_def_writer is not None:
            def_entry = colloc_def_writer.summary(self.files.root)
            def_entry["columns"] = list(DEFERRED_RELATED_COLLOCATIONS_COLUMNS)
            def_entry["json_columns"] = list(
                DEFERRED_RELATED_COLLOCATIONS_JSON_COLUMNS
            )
            def_entry["reasons"] = dict(
                sorted(
                    self.related_colloc_deferred_reasons.get(part, {}).items()
                )
            )
            def_entry["by_columns"] = dict(
                sorted(
                    self.related_colloc_deferred_by_cols.get(part, {}).items()
                )
            )
            colloc_entry["deferred_file"] = def_entry
        if templates := self.colloc_template_writers.get(part):
            colloc_entry["templates_file"] = self.files.related_file(
                templates,
                COLLOCATION_TEMPLATES_COLUMNS,
                COLLOCATION_TEMPLATES_JSON_COLUMNS,
            )
        return colloc_entry
