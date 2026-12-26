"""Writers and summary helpers of the ``source_words`` stage."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.constants import (
    TSV_SUFFIX,
)
from polmorfex.pipeline.related_cleanup import (
    RELATED_COLUMNS,
    RELATED_EQUAL_SENSE_MARKER,
    RELATED_JSON_COLUMNS,
    RELATED_KEY,
    RELATED_PHRASES_COLUMNS,
    RELATED_TAGS_SCHEMA_COLUMNS,
    RELATED_TAGS_SCHEMA_JSON_COLUMNS,
    RelatedNotes,
    RelatedPhrase,
    RelatedRow,
    extract_related_rows,
)
from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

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
class RelatedSidecars:
    """Related sidecar writers: related rows, phrases and tags."""

    files: TableFiles
    layout: ColumnLayout
    pl_cleanup: pl_cleanup_writers.PlCleanup
    related_writers: dict[str, TableTsvWriter] = field(default_factory=dict)
    related_rows_count: dict[str, int] = field(default_factory=dict)
    related_phrases_writers: dict[str, TableTsvWriter] = field(
        default_factory=dict
    )
    related_poorer: dict[str, int] = field(default_factory=dict)
    related_tags_writers: dict[str, TableTsvWriter] = field(
        default_factory=dict
    )
    related_tags_ids: dict[str, dict[str, str]] = field(default_factory=dict)
    related_collocations: dict[str, int] = field(default_factory=dict)
    related_notes: dict[str, RelatedNotes] = field(default_factory=dict)

    def write_related(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> None:
        """Split ``related.*`` into its tables."""
        if not self.layout.clean_related:
            return
        part = location[0]
        record_row, row = record
        listed = self.layout.listed
        split = extract_related_rows(row, listed.phrases if listed else None)
        if split.deferred:
            self.pl_cleanup.write_pl_deferred(
                stack, location, (record_row, split.deferred), sampling
            )
        self.related_poorer[part] = (
            self.related_poorer.get(part, 0) + split.poorer
        )
        acc = self.related_notes.setdefault(part, RelatedNotes())
        acc.self_references += split.notes.self_references
        self.related_collocations[part] = (
            self.related_collocations.get(part, 0) + split.collocations
        )
        if split.phrases:
            self.write_related_phrases(
                stack, location, (record_row, split.phrases), sampling
            )
        if split.related:
            self.write_related_list(
                stack, location, (record_row, split.related), sampling
            )

    def write_related_phrases(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[int, list[RelatedPhrase]],
        sampling: tuple[bool, str],
    ) -> None:
        """Write the untagged phrases of one record."""
        record_row, phrases = payload
        writer = self.files.sidecar_writer(
            stack,
            self.related_phrases_writers,
            location,
            ("related_phrases", RELATED_PHRASES_COLUMNS),
        )
        for phrase in phrases:
            self.files.write_row(writer, phrase.to_cells(record_row), sampling)

    def write_related_list(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[int, list[RelatedRow]],
        sampling: tuple[bool, str],
    ) -> None:
        """Write the related words of one record."""
        part, active_target = location
        record_row, related = payload
        rel_writer = self.files.sidecar_writer(
            stack,
            self.related_writers,
            location,
            ("related", RELATED_COLUMNS),
        )
        self.related_rows_count[part] = (
            self.related_rows_count.get(part, 0) + 1
        )
        for item in related:
            tags_id = (
                self.intern_related_tags(
                    stack, part, active_target, item.tags_json
                )
                if item.tags_json
                else ""
            )
            values = item.to_cells(record_row, tags_id)
            self.files.write_row(rel_writer, values, sampling)

    def intern_related_tags(
        self,
        stack: ExitStack,
        part: str,
        active_target: Path,
        tags_json: str,
    ) -> str:
        """Assign or return a schema ID for ``related.tags`` JSON."""
        mapping = self.related_tags_ids.setdefault(part, {})
        item_id = mapping.get(tags_json)
        if item_id is not None:
            return item_id
        item_id = str(len(mapping) + 1)
        mapping[tags_json] = item_id
        if part not in self.related_tags_writers:
            target = active_target.with_name(
                self.layout.sidecar_name(
                    part, f"related_tags_schemas{TSV_SUFFIX}"
                )
            )
            self.related_tags_writers[part] = TableTsvWriter.open(
                stack, target, list(RELATED_TAGS_SCHEMA_COLUMNS)
            )
        writer = self.related_tags_writers[part]
        pair = (item_id, tags_json)
        writer.write_public(
            pair,
            self.files.public_row(writer, pair),
            sampled=True,
            key=item_id,
        )
        return item_id

    def apply_related_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach normalized ``related.tsv`` summary metadata."""
        if not self.layout.clean_related:
            return
        entry: dict[str, Any] = {
            "equal_sense_marker": RELATED_EQUAL_SENSE_MARKER,
        }
        if writer := self.related_writers.get(part):
            entry.update(writer.summary(self.files.root))
            entry["columns"] = list(RELATED_COLUMNS)
            entry["json_columns"] = list(RELATED_JSON_COLUMNS)
            entry["affected_rows"] = self.related_rows_count.get(part, 0)
        if tags_writer := self.related_tags_writers.get(part):
            tags_entry = tags_writer.summary(self.files.root)
            tags_entry["columns"] = list(RELATED_TAGS_SCHEMA_COLUMNS)
            tags_entry["json_columns"] = list(RELATED_TAGS_SCHEMA_JSON_COLUMNS)
            entry["tags_schemas_file"] = tags_entry
        entry["dropped_collocations"] = self.related_collocations.get(part, 0)
        entry["removed_poorer_duplicates"] = self.related_poorer.get(part, 0)
        if phrases := self.related_phrases_writers.get(part):
            entry["phrases_file"] = self.files.related_file(
                phrases, RELATED_PHRASES_COLUMNS, ("word",)
            )
        if notes := self.related_notes.get(part):
            entry["kept_notes"] = {"self_references": notes.self_references}
        summary[RELATED_KEY] = entry
