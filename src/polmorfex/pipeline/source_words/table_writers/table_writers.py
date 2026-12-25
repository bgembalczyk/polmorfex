"""Writers and summary helpers of the ``source_words`` stage."""

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.sampling import in_canary_sample
from polmorfex.pipeline.conditional_defaults import (
    CONDITIONAL_DEFAULTS_KEY,
)
from polmorfex.pipeline.constants import (
    SENTENCE_START_COLUMN,
    TOKEN_ROWS_SUMMARY_KEY,
    TSV_SUFFIX,
)
from polmorfex.pipeline.derived_rows import (
    DERIVED_ROWS_KEY,
    EXCEPTIONS_COLUMNS,
    EXCEPTIONS_FILE_KEY,
    EXCEPTIONS_TABLE,
    KeptRow,
    RowFolder,
)
from polmorfex.pipeline.etymology_cleanup import (
    ETYMOLOGY_NODES_KEY,
    EtymologyNode,
)
from polmorfex.pipeline.form_cleanup import (
    COMPANION_TABLES_KEY,
    DEDUPLICATED_LISTS_KEY,
    DEFERRED_FORMS_KEY,
    DICTIONARY_COLUMNS_KEY,
    FILTERED_TEMPLATES_KEY,
    split_deferred_forms,
)
from polmorfex.pipeline.form_headers import (
    FORM_HEADERS_KEY,
)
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
    DeferredCells,
)
from polmorfex.pipeline.kaikki_en_cleanup import (
    KAIKKI_EN_SOURCE,
    PARADIGM_COLUMNS,
)
from polmorfex.pipeline.lifted_tables.constants import (
    DEPTHS_KEY,
    ESCAPED_KEY,
    FEATURES_KEY,
    LISTS_KEY,
    NULLABLE_KEY,
    OBJECTS_KEY,
    SEPARATOR,
)
from polmorfex.pipeline.lifted_tables.functions import part as lifted_part
from polmorfex.pipeline.nkjp_cleanup import (
    NKJP_LEMMAS_KEY,
    NKJP_SOURCE,
    clean_token_cells,
    lemmas_metadata,
)
from polmorfex.pipeline.obserwatorium_uw_cleanup import (
    UW_JSON_COLUMNS,
    UW_KEY,
    UW_REDIRECTS_PART,
    UW_TABLE_COLUMNS,
    uw_metadata,
    uw_record_row,
    uw_redirect_row,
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
from polmorfex.pipeline.plwordnet_cleanup import (
    PLWN_ENTRY_COLUMNS,
    PLWN_SYNSET_COLUMNS,
    PlWordNetEntryWriter,
    PlWordNetSynsetWriter,
)
from polmorfex.pipeline.related_cleanup import (
    RELATED_COLUMNS,
    RELATED_EQUAL_SENSE_MARKER,
    RELATED_JSON_COLUMNS,
    RELATED_KEY,
    RELATED_PHRASES_COLUMNS,
    RELATED_SOURCE_COLUMNS,
    RELATED_TAGS_SCHEMA_COLUMNS,
    RELATED_TAGS_SCHEMA_JSON_COLUMNS,
    RelatedNotes,
    RelatedPhrase,
    RelatedRow,
    extract_related_rows,
)
from polmorfex.pipeline.sample_words import (
    in_sample,
    row_words,
    sample_key,
)
from polmorfex.pipeline.sense_id import (
    SPLIT_ID_COLUMNS_KEY,
    expand_column_names,
    split_id_metadata,
)
from polmorfex.pipeline.singleton_lists import (
    COMPACT_BOOL_COLUMNS_KEY,
    CONSTANT_COLUMNS_KEY,
    DEDUPLICATED_ROWS_KEY,
    DEFERRED_DIRNAME,
    DERIVED_PREFIX_COLUMNS_KEY,
    DERIVED_TEMPLATE_COLUMNS_KEY,
    FILTERED_VALUE_PATTERNS_KEY,
    FILTERED_VALUES_KEY,
    MAPPED_COLUMNS_KEY,
    REQUIRED_COLUMNS_KEY,
    SHAPE_CONSTANT_COLUMNS_KEY,
    SPARSE_COLUMNS_KEY,
    UNIFORM_LISTS_KEY,
    UNQUOTED_JSON_COLUMNS_KEY,
    UNWRAPPED_LABELLED_KEY,
    UNWRAPPED_LIST_DEPTHS_KEY,
    UNWRAPPED_LISTS_KEY,
    UNWRAPPED_OBJECTS_KEY,
    collapse_uniform_row,
    drop_columns,
    expand_columns,
    expand_labelled_columns,
    filter_unwrapped_labelled,
    filter_unwrapped_objects,
)
from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter
from polmorfex.pipeline.source_words.table_writers.deferred_rows import (
    DeferredRows,
)
from polmorfex.pipeline.source_words.table_writers.derived_heads import (
    DerivedHeads,
)
from polmorfex.pipeline.source_words.table_writers.dictionaries import (
    Dictionaries,
)
from polmorfex.pipeline.source_words.table_writers.etymology_sidecars import (
    EtymologySidecars,
)
from polmorfex.pipeline.source_words.table_writers.paradigms import Paradigms
from polmorfex.pipeline.unisegments_cleanup import (
    COMPACT_COLUMNS,
    COMPACT_FEATURES_KEY,
    compact_row,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.ccpl_cleanup import (
        CcplTokenContext,
    )
    from polmorfex.pipeline.lifted_tables.row import Row
    from polmorfex.pipeline.source_words.table_writers.cell_cleanup import (
        CellCleanup,
    )
    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )
    from polmorfex.pipeline.source_words.table_writers.companions import (
        Companions,
    )
    from polmorfex.pipeline.source_words.table_writers.deferred_forms import (
        DeferredForms,
    )
    from polmorfex.pipeline.source_words.table_writers.form_exceptions import (
        FormExceptions,
    )
    from polmorfex.pipeline.source_words.table_writers.form_headers import (
        FormHeaders,
    )
    from polmorfex.pipeline.source_words.table_writers.list_cleanup import (
        ListCleanup,
    )
    from polmorfex.pipeline.source_words.table_writers.row_checks import (
        RowChecks,
    )
    from polmorfex.pipeline.source_words.table_writers.shared_cells import (
        SharedCells,
    )
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


_ITEM_TABLE_COLUMNS = {
    **PL_DEFERRED_COLUMNS,
    **DEFERRED_ELEMENT_COLUMNS,
    ITEMS_TABLE: ITEMS_COLUMNS,
}


def prune_lifted_mappings(filtered: dict[str, Any], omitted: set[str]) -> None:
    """Drop omitted leaves and emptied parent mappings iteratively."""
    changed = True
    while changed:
        changed = False
        for key in (LISTS_KEY, OBJECTS_KEY, FEATURES_KEY):
            mapping = filtered.get(key)
            if not mapping:
                continue
            non_empty: dict[str, tuple[str, ...]] = {}
            for parent, children in mapping.items():
                kept = tuple(
                    child
                    for child in children
                    if lifted_part(parent, child) not in omitted
                )
                if kept:
                    non_empty[parent] = kept
                elif parent not in omitted:
                    omitted.add(parent)
                    changed = True
            if non_empty:
                filtered[key] = non_empty
            else:
                filtered.pop(key, None)


def filter_sparse_metadata(
    described: dict[str, Any], sparse: tuple[str, ...]
) -> dict[str, Any]:
    """Remove dropped sparse columns from lifted-table metadata."""
    if not sparse:
        return described
    omitted = set(sparse)
    filtered = dict(described)
    if TOKEN_ROWS_SUMMARY_KEY in filtered:
        tokens = filtered[TOKEN_ROWS_SUMMARY_KEY]
        filtered[TOKEN_ROWS_SUMMARY_KEY] = {
            **tokens,
            "columns": drop_columns(tokens["columns"], sparse),
            "positions": drop_columns(tokens["positions"], sparse),
        }
    prune_lifted_mappings(filtered, omitted)
    if DEPTHS_KEY in filtered:
        depths = {
            name: depth
            for name, depth in filtered[DEPTHS_KEY].items()
            if name not in omitted
        }
        if depths:
            filtered[DEPTHS_KEY] = depths
        else:
            filtered.pop(DEPTHS_KEY, None)
    for key in (NULLABLE_KEY, ESCAPED_KEY):
        if key in filtered:
            kept_list = [name for name in filtered[key] if name not in omitted]
            if kept_list:
                filtered[key] = kept_list
            else:
                filtered.pop(key, None)
    return filtered


@dataclass(slots=True)
class TableWriters:
    """Active and deferred TSV writers for one Stage 00b table."""

    files: TableFiles
    layout: ColumnLayout
    checks: RowChecks
    cells: CellCleanup
    list_cleanup: ListCleanup
    columns: list[str]
    json_columns: list[str]
    uniform_lists: tuple[str, ...]
    plwn_writer: PlWordNetSynsetWriter | PlWordNetEntryWriter | None
    deduplicate_rows: bool
    row_folder: RowFolder | None
    shared: SharedCells
    companions: Companions
    form_deferred: DeferredForms
    headers: FormHeaders
    active: dict[str, TableTsvWriter]
    form_exceptions: FormExceptions
    related_writers: dict[str, TableTsvWriter]
    related_rows_count: dict[str, int]
    related_phrases_writers: dict[str, TableTsvWriter]
    related_poorer: dict[str, int]
    related_tags_writers: dict[str, TableTsvWriter]
    related_tags_ids: dict[str, dict[str, str]]
    related_collocations: dict[str, int]
    related_notes: dict[str, RelatedNotes]
    pl_form_stats: dict[str, PlFormCleanupStats]
    pl_ety_writers: dict[str, TableTsvWriter]
    pl_ety_rows: dict[str, int]
    pl_ety_link_writers: dict[str, TableTsvWriter]
    pl_ety_link_rows: dict[str, int]
    pl_deferred: dict[tuple[str, str], TableTsvWriter]
    pl_deferred_reasons: dict[tuple[str, str], dict[str, int]]
    derived_exceptions: dict[str, TableTsvWriter]
    uw_writers: dict[str, dict[str, TableTsvWriter]] = field(
        default_factory=dict
    )
    ccpl_context: CcplTokenContext | None = None
    deferred_rows: DeferredRows = field(init=False)
    dictionaries: Dictionaries = field(init=False)
    derived_heads: DerivedHeads = field(init=False)
    paradigms: Paradigms = field(init=False)
    etymology_sidecars: EtymologySidecars = field(init=False)

    def __post_init__(self) -> None:
        """Build the helper classes from files, layout and columns."""
        self.deferred_rows = DeferredRows(
            files=self.files, columns=self.columns
        )
        self.dictionaries = Dictionaries(files=self.files, layout=self.layout)
        self.derived_heads = DerivedHeads(
            files=self.files, layout=self.layout, shared=self.shared
        )
        self.paradigms = Paradigms(files=self.files, layout=self.layout)
        self.etymology_sidecars = EtymologySidecars(
            files=self.files, layout=self.layout
        )

    def _plwn_columns(self) -> list[str]:
        """Return physical header columns when normalizing plWordNet."""
        if isinstance(self.plwn_writer, PlWordNetSynsetWriter):
            return list(PLWN_SYNSET_COLUMNS)
        return list(PLWN_ENTRY_COLUMNS)

    def _header(self, part_cols: list[str]) -> list[str]:
        """Return the header of an active table with ``part_cols``."""
        if self.plwn_writer is not None:
            return self._plwn_columns()
        if self.layout.compacts():
            return list(COMPACT_COLUMNS)
        return self.shared.stored_names(part_cols)

    def _open_active(self, stack: ExitStack, part: str, target: Path) -> None:
        """Open the active TSV of ``part`` once, with its header."""
        if part not in self.active:
            header = self._header(self.layout.columns_for(part))
            self.active[part] = TableTsvWriter.open(
                stack, target, header, self.files.dropped(target)
            )

    def write(
        self,
        stack: ExitStack,
        part: str,
        target: Path,
        row: Row,
        key: str,
    ) -> None:
        """Write one row to the active or deferred table."""
        if self.deduplicate_rows and self.list_cleanup.is_duplicate_row(
            part, row
        ):
            return
        words = row_words(self.files.source, row, self.json_columns)
        word = sample_key(words, row.get("id") or key)
        sampled = (
            in_sample(words)
            if words
            else in_canary_sample(word, SAMPLE_MODULUS)
        )
        processed, reason, defer_cols = self.checks.prepare_row(
            row, self.ccpl_context
        )
        ety_nodes: tuple[EtymologyNode, ...] = ()
        if not defer_cols:
            ety_nodes, reason, defer_cols = (
                self.checks.check_post_prepare_deferral(part, processed)
            )
            if defer_cols:
                processed = row
        if defer_cols:
            if SENTENCE_START_COLUMN in row:
                msg = f"A deferred token would shift the sentences: {row}"
                raise ValueError(msg)
            self._open_active(stack, part, target)
            self.deferred_rows.write(
                stack,
                (part, target),
                (processed, reason, defer_cols),
                (sampled, word),
            )
            return
        active_part = part
        active_target = target
        if matched_split := self.layout.matching_split(processed):
            active_part = matched_split.table_name
            active_target = target.with_name(f"{active_part}{TSV_SUFFIX}")
        part_cols = self.layout.columns_for(active_part)
        if active_part not in self.active:
            self.active[active_part] = TableTsvWriter.open(
                stack,
                active_target,
                self._header(part_cols),
                self.files.dropped(active_target),
            )
        writer = self.active[active_part]
        self.cells.count_placeholders(active_part, row, part_cols)
        processed = self._transform_active_row(
            stack,
            (part, active_part, active_target),
            (writer.rows + 1, processed, part_cols),
            (sampled, word),
        )
        if ety_nodes and self.layout.part_has_col(
            active_part, "etymology_templates.name"
        ):
            self._write_etymology_nodes(
                stack,
                (active_part, active_target),
                (writer.rows + 1, ety_nodes),
                (sampled, word),
            )
        items = self.paradigms.write_long_etymology(
            stack,
            (active_part, active_target),
            (writer.rows + 1, processed, ety_nodes),
            (sampled, word),
        )
        self._write_pl_deferred(
            stack,
            (active_part, active_target),
            (writer.rows + 1, items),
            (sampled, word),
        )
        values: tuple[str, ...] = (
            self.plwn_writer.write_row(
                stack,
                writer.rows + 1,
                processed,
                sampled=sampled,
                key=word,
            )
            if self.plwn_writer is not None
            else self.shared.stored_values(
                stack, (active_part, active_target), part_cols, processed
            )
        )
        if self.layout.compacts():
            compact = self._defer_listed_items(
                stack,
                (active_part, active_target),
                (writer.rows + 1, compact_row(processed)),
                (sampled, word),
            )
            values = tuple(compact.values())
        writer.write_public(
            values,
            self.files.public_row(writer, values),
            sampled=sampled,
            key=word,
        )

    def write_kept(
        self, stack: ExitStack, part: str, target: Path, kept: KeptRow
    ) -> None:
        """Write a row and the derived rows the source does not have."""
        before = self.active[part].rows if part in self.active else 0
        self.write(stack, part, target, kept.row, kept.key)
        if not kept.is_base:
            return
        if part not in self.active or self.active[part].rows == before:
            msg = f"Base row is not in the table {part!r}: {kept.row}"
            raise ValueError(msg)
        for tag in kept.missing:
            values = (str(before + 1), tag)
            writer = self.files.sidecar_writer(
                stack,
                self.derived_exceptions,
                (part, target),
                (EXCEPTIONS_TABLE, EXCEPTIONS_COLUMNS),
            )
            words = row_words(self.files.source, kept.row, self.json_columns)
            self.files.write_row(
                writer,
                values,
                (in_sample(words), sample_key(words, kept.key)),
            )

    def _write_etymology_nodes(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[int, tuple[EtymologyNode, ...]],
        sampling: tuple[bool, str],
    ) -> None:
        """Defer the listed nodes and write the others."""
        record_row, nodes = payload
        if self.layout.listed is not None:
            nodes, items = self.etymology_sidecars.split_nodes(
                record_row, nodes
            )
            if items:
                self._write_pl_deferred(
                    stack, location, (record_row, items), sampling
                )
            if not nodes:
                return
        self.etymology_sidecars.write_etymology_nodes(
            stack, location, (record_row, nodes), sampling
        )

    def _transform_active_row(
        self,
        stack: ExitStack,
        parts: tuple[str, str, Path],
        payload: tuple[int, dict[str, str], list[str]],
        sampling: tuple[bool, str],
    ) -> dict[str, str]:
        """Run active-only form deferral, dedup, collapse and dicts."""
        part, active_part, active_target = parts
        record_row, processed, part_cols = payload
        if self.checks.form_deferral and self.layout.part_has_col(
            active_part, "forms.form"
        ):
            processed, deferred_items = split_deferred_forms(
                processed, self.checks.form_deferral
            )
            if deferred_items:
                df_writer = self.form_deferred.writer(
                    stack,
                    active_part,
                    active_target,
                    self.checks.form_deferral,
                )
                self.form_deferred.write(
                    df_writer,
                    active_part,
                    (record_row, processed, deferred_items),
                    sampling,
                )
        part_cols_set = {*part_cols, *self.layout.relocated(active_part)}
        if self.checks.form_header_rule and self.layout.part_has_col(
            active_part, "forms.form"
        ):
            processed = self.headers.extract(
                stack,
                (active_part, active_target),
                (record_row, processed),
                sampling,
            )
        items = self.paradigms.write_alternatives(
            stack,
            (active_part, active_target),
            (record_row, processed),
            sampling,
        )
        self._write_pl_deferred(
            stack, (active_part, active_target), (record_row, items), sampling
        )
        if self.checks.template_filters:
            processed = self.list_cleanup.filter_templates(
                active_part, processed, part_cols_set
            )
        if (
            self.layout.clean_etymology
            and "etymology_templates.name" in part_cols_set
        ):
            processed = self.list_cleanup.clean_etymology_active(
                active_part, processed
            )
        processed = self._clean_pl_forms(active_part, processed)
        if self.list_cleanup.dedup_groups:
            processed = self.list_cleanup.deduplicate_lists(
                active_part, processed, part_cols_set
            )
        processed = self._defer_pl_items(
            stack,
            (active_part, active_target),
            (record_row, processed),
            sampling,
        )
        if self.uniform_lists:
            processed = collapse_uniform_row(processed, self.uniform_lists)
        if self.layout.forms_source_rule and self.layout.part_has_col(
            active_part, self.layout.forms_source_rule.source_column
        ):
            self.form_exceptions.extract_forms_source(
                stack,
                (active_part, active_target),
                (record_row, processed),
                sampling,
            )
        self.form_exceptions.extract_forms_sense_index(
            stack,
            (active_part, active_target),
            (record_row, processed),
            sampling,
        )
        self._write_related(
            stack,
            (active_part, active_target),
            (record_row, processed),
            sampling,
        )
        self._write_pl_etymology(
            stack,
            (active_part, active_target),
            (record_row, processed),
            sampling,
        )
        # Last user of the full list of forms: it may shorten it.
        self.cells.compact_pl_cells(processed)
        self.cells.compact_sense_index_cell(processed, part_cols_set)
        self.derived_heads.extract_derived_heads(
            stack,
            (active_part, active_target),
            (record_row, processed),
            sampling,
        )
        self.paradigms.compact_records(
            stack,
            (active_part, active_target),
            (record_row, processed),
            sampling,
        )
        self.cells.clear_null_cells(processed, part_cols_set)
        self.cells.compact_scalars(processed, part_cols_set)
        processed = self.cells.apply_text_cleanup(
            active_part, processed, part_cols_set
        )
        processed = self._clean_uw(
            stack,
            (active_part, active_target),
            (record_row, processed),
            sampling,
        )
        processed = self._defer_listed_items(
            stack,
            (active_part, active_target),
            (record_row, processed),
            sampling,
        )
        processed = self._clean_tokens(
            stack,
            (active_part, active_target),
            (record_row, processed),
            sampling,
        )
        if self.layout.dictionary_specs:
            processed = self.dictionaries.encode_dictionaries(
                stack, active_part, active_target, processed, part_cols_set
            )
        self.etymology_sidecars.write_etymology_links(
            stack,
            (part, active_part, active_target),
            (record_row, processed),
            sampling,
        )
        items = self.companions.write_companions(
            stack,
            (active_part, active_target),
            (record_row, processed),
            sampling,
        )
        self._write_pl_deferred(
            stack, (active_part, active_target), (record_row, items), sampling
        )
        return processed

    def _clean_uw(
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
        if items:
            self._write_pl_deferred(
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

    def _write_related(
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
            self._write_pl_deferred(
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
            self._write_related_phrases(
                stack, location, (record_row, split.phrases), sampling
            )
        if split.related:
            self._write_related_list(
                stack, location, (record_row, split.related), sampling
            )

    def _write_related_phrases(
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

    def _write_related_list(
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
                self._intern_related_tags(
                    stack, part, active_target, item.tags_json
                )
                if item.tags_json
                else ""
            )
            values = item.to_cells(record_row, tags_id)
            self.files.write_row(rel_writer, values, sampling)

    def _intern_related_tags(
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

    def _clean_pl_forms(
        self, part: str, row: dict[str, str]
    ) -> dict[str, str]:
        """Clean citation tags and split unambiguous form variants."""
        if not self.cells.clean_pl_forms:
            return row
        updated, stats = clean_pl_forms_row(row)
        self.pl_form_stats.setdefault(part, PlFormCleanupStats()).merge(stats)
        return updated

    def _defer_pl_items(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> dict[str, str]:
        """Move broken Kaikki PL forms, glosses and links aside."""
        record_row, row = record
        if not self.cells.clean_pl_forms:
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
            self._write_pl_deferred(
                stack, location, (record_row, items), sampling
            )
        return row

    def _defer_listed_items(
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
            self._write_pl_deferred(
                stack, location, (record_row, items), sampling
            )
        return row

    def _clean_tokens(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> dict[str, str]:
        """Shorten the NKJP1M cells and move broken lemmas aside."""
        record_row, row = record
        if self.files.source != NKJP_SOURCE or "lemmas" not in row:
            return row
        if items := clean_token_cells(row):
            self._write_pl_deferred(
                stack, location, (record_row, items), sampling
            )
        return row

    def _write_pl_deferred(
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
                    stack, target, list(_ITEM_TABLE_COLUMNS[item.table])
                )
            self.files.write_row(
                self.pl_deferred[key], item.to_cells(record_row), sampling
            )
            reasons = self.pl_deferred_reasons.setdefault(key, {})
            reasons[item.reason] = reasons.get(item.reason, 0) + 1

    def _apply_pl_deferred_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach metadata of the tables of deferred items."""
        entries: dict[str, Any] = {}
        for (owner, table), writer in sorted(self.pl_deferred.items()):
            if owner != part:
                continue
            entry = writer.summary(self.files.root)
            columns = list(_ITEM_TABLE_COLUMNS[table])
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

    def _write_pl_etymology(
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

    def _plwn_summary(
        self, summary: dict[str, Any], part: str, part_cols_set: set[str]
    ) -> dict[str, Any]:
        """Build simplified summary for normalized plWordNet tables."""
        summary["columns"] = self._plwn_columns()
        summary["json_columns"] = []
        self._apply_column_metadata(summary, part, part_cols_set)
        if part in self.deferred_rows.deferred:
            summary["deferred_file"] = self.deferred_rows.deferred[
                part
            ].deferred_summary(
                self.files.root,
                (self.columns, self.json_columns),
                self.deferred_rows.deferred_by_reason[part],
                self.deferred_rows.deferred_by_cols[part],
            )
        return summary

    def _finish_active_summary(
        self,
        summary: dict[str, Any],
        part: str,
        part_cols_set: set[str],
    ) -> dict[str, Any]:
        """Attach sidecar summaries to an active table summary."""
        if part in self.deferred_rows.deferred:
            summary["deferred_file"] = self.deferred_rows.deferred[
                part
            ].deferred_summary(
                self.files.root,
                (self.columns, self.json_columns),
                self.deferred_rows.deferred_by_reason[part],
                self.deferred_rows.deferred_by_cols[part],
            )
        if part in self.form_deferred.deferred_forms:
            summary[DEFERRED_FORMS_KEY] = self.form_deferred.deferred_forms[
                part
            ].deferred_forms_summary(
                self.files.root,
                self.form_deferred.deferred_forms_reasons[part],
                self.form_deferred.deferred_forms_rows[part],
            )
        if part in self.etymology_sidecars.etymology_nodes:
            node_writer = self.etymology_sidecars.etymology_nodes[part]
            summary[ETYMOLOGY_NODES_KEY] = node_writer.etymology_nodes_summary(
                self.files.root,
                self.etymology_sidecars.etymology_nodes_rows[part],
                constant=self.etymology_sidecars.constant_node_columns(part),
            )
        self.etymology_sidecars.apply_etymology_links_metadata(summary, part)
        self._apply_related_metadata(summary, part)
        self._apply_pl_etymology_metadata(summary, part)
        self._apply_pl_deferred_metadata(summary, part)
        if self.checks.form_header_rule and (
            part in self.headers.form_headers
            or self.headers.form_headers_standard.get(part, 0) > 0
        ):
            summary[FORM_HEADERS_KEY] = TableTsvWriter.form_headers_summary(
                self.files.root,
                self.headers.form_headers.get(part),
                self.checks.form_header_rule,
                (
                    self.headers.form_headers_rows.get(part, 0),
                    self.headers.form_headers_standard.get(part, 0),
                ),
            )
        self._apply_derived_row_metadata(summary, part)
        self.paradigms.apply_paradigm_metadata(summary, part)
        self._apply_uw_metadata(summary, part)
        _ = part_cols_set
        return summary

    def _apply_uw_metadata(self, summary: dict[str, Any], part: str) -> None:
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

    def active_summary(
        self, part: str, base_lifted: dict[str, Any]
    ) -> dict[str, Any]:
        """Return the summary dictionary of one active table."""
        part_cols = self.layout.columns_for(part)
        relocated = self.layout.relocated(part)
        part_cols_set = {*part_cols, *relocated}
        omitted = self.layout.omitted_for(part)
        if part in self.paradigms.alternatives and not self.layout.is_paradigm(
            part
        ):
            kept = {"forms.form", "forms.source", "forms.tags"}
            omitted = tuple(col for col in omitted if col not in kept)
        part_consts = self.layout.constants_for(part)
        raw_objs = filter_unwrapped_objects(
            self.checks.unwrapped_objs, omitted
        )
        dead_objs = tuple(
            name
            for name, keys in raw_objs.items()
            if not keys
            and not any(
                col.startswith(f"{name.rpartition(SEPARATOR)[0]}{SEPARATOR}")
                for col in (*part_cols_set, *part_consts)
            )
        )
        lifted_meta = filter_sparse_metadata(
            base_lifted, (*omitted, *dead_objs)
        )
        part_dict_cols = tuple(
            spec.column
            for spec in self.layout.dict_specs_for(part)
            if not spec.element_wise
            and self.dictionaries.dict_key(part, spec)
            in self.dictionaries.dict_writers
        )
        companion_cols = tuple(
            col for _, cols in self.layout.companions_for(part) for col in cols
        )
        companion_cols_set = set(companion_cols)
        part_derived_head = self.layout.derived_head_cols_for(part)
        part_derived_set = set(part_derived_head)
        part_derived_src = (
            (self.layout.forms_source_rule.source_column,)
            if self.layout.forms_source_rule
            and self.layout.part_has_col(
                part, self.layout.forms_source_rule.source_column
            )
            else ()
        )
        part_derived_si = (
            (self.layout.forms_sense_index_rule.target_column,)
            if self.layout.forms_sense_index_rule
            and self.layout.part_has_col(
                part, self.layout.forms_sense_index_rule.target_column
            )
            else ()
        )
        part_compact_si = (
            (self.cells.compact_sense_index.column,)
            if self.cells.compact_sense_index
            and self.cells.compact_sense_index.column in part_cols_set
            else ()
        )
        part_extracted_links = (
            ("etymology_links",)
            if self.layout.clean_etymology
            and self.layout.part_has_col(part, "etymology_links")
            else ()
        )
        active_json = drop_columns(
            expand_labelled_columns(
                expand_columns(self.json_columns, self.checks.unwrapped_objs),
                self.checks.unwrapped_labelled,
            ),
            (
                *omitted,
                *part_consts,
                *self.checks.mapped,
                *self.checks.derived_prefixes,
                *self.cells.compact_bools,
                *self.cells.unquoted_json,
                *self.checks.shape_constants,
                *companion_cols,
                *part_derived_head,
                *part_derived_src,
                *part_derived_si,
                *part_compact_si,
                *part_extracted_links,
                *relocated,
                *(PARADIGM_COLUMNS if self.layout.is_paradigm(part) else ()),
                *(RELATED_SOURCE_COLUMNS if self.layout.clean_related else ()),
                *(
                    ("etymology_texts", "etymology_links")
                    if self.layout.clean_pl_etymology
                    else ()
                ),
                *part_dict_cols,
            ),
        )
        active_unwrapped_objs = {
            name: keys
            for name, keys in raw_objs.items()
            if name not in dead_objs
        }
        active_unwrapped_labelled = filter_unwrapped_labelled(
            self.checks.unwrapped_labelled, omitted
        )
        labelled_triples = {
            lifted_part(prefix, key)
            for prefix in active_unwrapped_labelled
            for key in ("label", "text", "html")
        }
        part_unwrapped = [
            col
            for col in self.checks.unwrapped
            if col in part_cols_set
            or col in part_consts
            or col in companion_cols_set
            or col in part_derived_set
            or col in active_unwrapped_objs
            or col in labelled_triples
            or (self.layout.clean_pl_etymology and col == "etymology_texts")
        ]
        summary = self.active[part].summary(self.files.root)
        if self.plwn_writer is not None:
            return self._plwn_summary(summary, part, part_cols_set)
        summary["columns"] = self.shared.stored_names(part_cols)
        summary["json_columns"] = expand_column_names(
            active_json, self.shared.split_ids
        )
        if part_split_ids := split_id_metadata(
            part_cols, self.shared.split_ids
        ):
            summary[SPLIT_ID_COLUMNS_KEY] = part_split_ids
        if part_unwrapped:
            summary[UNWRAPPED_LISTS_KEY] = part_unwrapped
        part_depths = {
            col: depth
            for col, depth in self.checks.unwrapped_depths.items()
            if col in part_cols_set
        }
        if part_depths:
            summary[UNWRAPPED_LIST_DEPTHS_KEY] = part_depths
        if active_unwrapped_objs:
            summary[UNWRAPPED_OBJECTS_KEY] = {
                name: list(keys)
                for name, keys in active_unwrapped_objs.items()
            }
        if active_unwrapped_labelled:
            summary[UNWRAPPED_LABELLED_KEY] = {
                name: list(labels)
                for name, labels in active_unwrapped_labelled.items()
            }
        if self.files.source == NKJP_SOURCE and "lemmas" in part_cols_set:
            summary[NKJP_LEMMAS_KEY] = lemmas_metadata()
        self.shared.apply_shared_metadata(summary, part)
        self._apply_column_metadata(summary, part, part_cols_set)
        summary.update(lifted_meta)
        if self.layout.compacts():
            summary[COMPACT_FEATURES_KEY] = {"restored_columns": part_cols}
            summary["columns"] = list(COMPACT_COLUMNS)
            summary["json_columns"] = []
        return self._finish_active_summary(summary, part, part_cols_set)

    def _apply_derived_row_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach metadata of left out rows and derived columns."""
        if self.row_folder is not None:
            entry = self.row_folder.metadata()
            if exc_writer := self.derived_exceptions.get(part):
                exc = exc_writer.summary(self.files.root)
                exc["columns"] = list(EXCEPTIONS_COLUMNS)
                exc["json_columns"] = []
                entry[EXCEPTIONS_FILE_KEY] = exc
            summary[DERIVED_ROWS_KEY] = entry
        self.form_exceptions.apply_forms_source_metadata(summary, part)
        self.form_exceptions.apply_forms_sense_index_metadata(summary, part)
        self.derived_heads.apply_head_metadata(summary, part)

    def _apply_pl_etymology_metadata(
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

    def _apply_related_metadata(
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

    def _apply_column_metadata(
        self,
        summary: dict[str, Any],
        part: str,
        part_cols_set: set[str],
    ) -> None:
        """Attach column-level filtering and collapse metadata."""
        if self.layout.sparse and part not in self.layout.splits:
            summary[SPARSE_COLUMNS_KEY] = list(self.layout.sparse)
        part_comp_cols = {
            col for _, cols in self.layout.companions_for(part) for col in cols
        }
        part_all_cols = part_cols_set | part_comp_cols
        part_required = [c for c in self.checks.required if c in part_all_cols]
        if part_required:
            summary[REQUIRED_COLUMNS_KEY] = part_required
        if part_consts := self.layout.constants_for(part):
            summary[CONSTANT_COLUMNS_KEY] = part_consts
        self._apply_derived_metadata(summary, part, part_cols_set)

    def _apply_derived_metadata(
        self,
        summary: dict[str, Any],
        part: str,
        part_cols_set: set[str],
    ) -> None:
        """Attach mapped, shape, dedup, uniform and dictionary meta."""
        if dup_count := self.list_cleanup.dropped_dup_rows.get(part, 0):
            summary[DEDUPLICATED_ROWS_KEY] = dup_count
        part_mapped = {
            target: {
                "source": src,
                "mapping": dict(
                    sorted(
                        self.checks.mapped_values.get(
                            (part, target), {}
                        ).items()
                    )
                ),
            }
            for target, src in self.checks.mapped.items()
            if (part, target) in self.checks.mapped_values
        }
        if part_mapped:
            summary[MAPPED_COLUMNS_KEY] = part_mapped
        if self.checks.derived_prefixes:
            summary[DERIVED_PREFIX_COLUMNS_KEY] = {
                target: {"source": spec.source, "separator": spec.separator}
                for target, spec in self.checks.derived_prefixes.items()
            }
        if self.checks.derived_templates:
            summary[DERIVED_TEMPLATE_COLUMNS_KEY] = {
                target: {"source": spec.source, "prefix": spec.prefix}
                for target, spec in self.checks.derived_templates.items()
            }
        part_compact_bools = [
            c for c in self.cells.compact_bools if c in part_cols_set
        ]
        if part_compact_bools:
            summary[COMPACT_BOOL_COLUMNS_KEY] = part_compact_bools
        part_unquoted = [
            c for c in self.cells.unquoted_json if c in part_cols_set
        ]
        if part_unquoted:
            summary[UNQUOTED_JSON_COLUMNS_KEY] = part_unquoted
        if self.checks.shape_constants:
            summary[SHAPE_CONSTANT_COLUMNS_KEY] = {
                col: {
                    "template": spec.template_column,
                    "value": spec.leaf_value,
                }
                for col, spec in self.checks.shape_constants.items()
            }
        part_comp_cols = {
            col for _, cols in self.layout.companions_for(part) for col in cols
        }
        part_all_cols = part_cols_set | part_comp_cols
        part_filtered = {
            col: sorted(vals)
            for col, vals in self.checks.filtered_values.items()
            if col in part_all_cols
        }
        if part_filtered:
            summary[FILTERED_VALUES_KEY] = part_filtered
        part_patterns = {
            col: [pat.pattern for pat in pats]
            for col, pats in self.checks.filtered_patterns.items()
            if col in part_all_cols
        }
        if part_patterns:
            summary[FILTERED_VALUE_PATTERNS_KEY] = part_patterns
        self._apply_collection_metadata(summary, part, part_cols_set)

    def _apply_collection_metadata(
        self,
        summary: dict[str, Any],
        part: str,
        part_cols_set: set[str],
    ) -> None:
        """Attach uniform, template, dedup, dict, and companion meta."""
        part_uniform = [c for c in self.uniform_lists if c in part_cols_set]
        if part_uniform:
            summary[UNIFORM_LISTS_KEY] = part_uniform
        self.cells.apply_empty_and_compact_metadata(
            summary, part, part_cols_set
        )
        part_tmpl_filt = {
            rule.group: {
                "excluded_names": sorted(rule.excluded_names),
                "affected_rows": self.list_cleanup.tmpl_filtered_affected.get(
                    (part, rule.group), 0
                ),
                "removed_items": self.list_cleanup.tmpl_filtered_removed.get(
                    (part, rule.group), 0
                ),
            }
            for rule in self.checks.template_filters
            if set(rule.columns) <= part_cols_set
        }
        if part_tmpl_filt:
            summary[FILTERED_TEMPLATES_KEY] = part_tmpl_filt
        part_all_cols = self.layout.dedup_available_cols(part, part_cols_set)
        part_dedup = {
            group: {
                "columns": list(cols),
                "affected_rows": self.list_cleanup.dedup_affected.get(
                    (part, group), 0
                ),
                "removed_items": self.list_cleanup.dedup_removed.get(
                    (part, group), 0
                ),
            }
            for group, cols in self.list_cleanup.dedup_groups.items()
            if set(cols) <= part_all_cols
        }
        if part_dedup:
            summary[DEDUPLICATED_LISTS_KEY] = part_dedup
        if self.cells.conditional_defaults:
            summary[CONDITIONAL_DEFAULTS_KEY] = {
                rule.column: rule.metadata()
                for rule in self.cells.conditional_defaults
            }
        part_dicts = {
            spec.column: self.dictionaries.dict_writers[
                self.dictionaries.dict_key(part, spec)
            ].dictionary_summary(self.files.root, spec)
            for spec in self.layout.dict_specs_for(part)
            if self.dictionaries.dict_key(part, spec)
            in self.dictionaries.dict_writers
        }
        if part_dicts:
            summary[DICTIONARY_COLUMNS_KEY] = part_dicts
        part_companions = {
            spec.table_name: TableTsvWriter.companion_summary(
                self.files.root,
                self.companions.companion_writers.get((part, spec.table_name)),
                spec,
                val_cols,
                self.shared.split_ids,
            )
            for spec, val_cols in self.layout.companions_for(part)
            if (part, spec.table_name) in self.companions.companion_writers
            or spec.always_record
        }
        if part_companions:
            summary[COMPANION_TABLES_KEY] = part_companions
