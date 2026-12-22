"""Functions of the ``source_words`` stage."""

import json
import re
import shutil
import time
from contextlib import ExitStack
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.io import (
    SampledTsvWriter,
    atomic_stage,
    escape,
    load_yaml,
    write_summary_yaml,
)
from polmorfex.core.parallel import parallel_map, worker_count
from polmorfex.core.paths import SOURCE_WORDS_DIRNAME, SUMMARY_FILENAME
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import public_source_ids, require_supported
from polmorfex.pipeline.etymology_cleanup import (
    ETYMOLOGY_CLEANUP_SOURCES,
    ETYMOLOGY_LINK_COLUMNS,
    ETYMOLOGY_LINK_JSON_COLUMNS,
    ETYMOLOGY_LINKS_KEY,
    ETYMOLOGY_NODE_COLUMNS,
    ETYMOLOGY_NODE_JSON_COLUMNS,
    ETYMOLOGY_NODES_KEY,
    UNPARSABLE_ETYMOLOGY_REASON,
    EtymologyNode,
    clean_etymology_row,
    extract_etymology_links,
    strip_ety_template_args,
    strip_tsv_column,
)
from polmorfex.pipeline.form_cleanup import (
    COMPANION_TABLES_KEY,
    DEDUPLICATED_LISTS_KEY,
    DEFERRED_FORM_COLUMNS,
    DEFERRED_FORM_JSON_COLUMNS,
    DEFERRED_FORMS_KEY,
    DERIVED_FORMS_SENSE_INDEX_KEY,
    DERIVED_FORMS_SOURCE_KEY,
    DICTIONARY_COLUMNS_KEY,
    FILTERED_TEMPLATES_KEY,
    FORMS_SENSE_INDEX_EXCEPTION_COLUMNS,
    FORMS_SOURCE_EXCEPTION_COLUMNS,
    ROW_KEY_COLUMNS,
    CompanionTableSpec,
    DeferredFormRow,
    DictionaryColumnSpec,
    FormDeferralRule,
    FormsSenseIndexRule,
    FormsSourceRule,
    TemplateFilterRule,
    companion_tables_for,
    deduplicate_row_lists,
    deduplicate_slot_tags,
    deduplicated_lists_for,
    derived_forms_sense_index_summary,
    derived_forms_source_summary,
    dictionary_columns_for,
    extract_forms_sense_index_exception,
    extract_forms_source_exception,
    filter_template_group,
    form_deferral_rule_for,
    forms_sense_index_rule_for,
    forms_source_rule_for,
    split_deferred_forms,
    strip_implicit_tag,
    template_filters_for,
)
from polmorfex.pipeline.form_headers import (
    FORM_HEADER_COLUMNS,
    FORM_HEADER_JSON_COLUMNS,
    FORM_HEADERS_KEY,
    FormHeaderRow,
    FormHeaderRule,
    default_rule_summary,
    extract_form_headers,
    form_header_rule_for,
)
from polmorfex.pipeline.inflected_cleanup import (
    DERIVED_HEAD_TEMPLATES_KEY,
    DerivedHeadRule,
    derived_head_rules_for,
    derived_head_summary,
    extract_inflected_head_templates,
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
from polmorfex.pipeline.pl_cleanup import (
    PL_CLEANUP_SOURCES,
    PL_ETYMOLOGY_COLUMNS,
    PL_ETYMOLOGY_JSON_COLUMNS,
    PL_ETYMOLOGY_KEY,
    PL_ETYMOLOGY_LINK_COLUMNS,
    PL_ETYMOLOGY_LINK_DEFAULT_SUFFIX,
    PL_ETYMOLOGY_LINK_EQUAL_MARKER,
    PL_ETYMOLOGY_LINK_JSON_COLUMNS,
    PL_FORMS_CLEANUP_KEY,
    PlFormCleanupStats,
    clean_pl_forms_row,
    encode_pl_etymology_links,
)
from polmorfex.pipeline.plwordnet_cleanup import (
    PLWN_ENTRIES_KEY,
    PLWN_ENTRY_COLUMNS,
    PLWN_ENTRY_SOURCE_COLUMNS,
    PLWN_SOURCE,
    PLWN_SYNSET_COLUMNS,
    PLWN_SYNSET_SOURCE_COLUMNS,
    PLWN_SYNSETS_KEY,
    PlWordNetEntryWriter,
    PlWordNetSynsetWriter,
    write_plwn_relation_types,
)
from polmorfex.pipeline.related_cleanup import (
    RELATED_CLEANUP_SOURCES,
    RELATED_COLLOCATIONS_COLUMNS,
    RELATED_COLLOCATIONS_JSON_COLUMNS,
    RELATED_COLUMNS,
    RELATED_EQUAL_SENSE_MARKER,
    RELATED_JSON_COLUMNS,
    RELATED_KEY,
    RELATED_SOURCE_COLUMNS,
    RELATED_TAGS_SCHEMA_COLUMNS,
    RELATED_TAGS_SCHEMA_JSON_COLUMNS,
    RelatedNotes,
    extract_related_rows,
)
from polmorfex.pipeline.sample_words import (
    in_sample,
    row_words,
    sample_key,
)
from polmorfex.pipeline.sense_id import (
    SPLIT_ID_COLUMNS_KEY,
    SplitIdSpec,
    expand_column_names,
    expand_row_values,
    split_id_columns_for,
    split_id_metadata,
)
from polmorfex.pipeline.singleton_lists import (
    AMBIGUOUS_MAPPED_REASON,
    COMPACT_BOOL_COLUMNS,
    COMPACT_BOOL_COLUMNS_KEY,
    COMPACT_SENSE_INDEX,
    COMPACT_SENSE_INDEX_KEY,
    CONSTANT_COLUMNS_KEY,
    DEDUPLICATE_ROWS,
    DEDUPLICATED_ROWS_KEY,
    DEFER_METADATA_COLUMNS,
    DEFERRED_DIRNAME,
    DERIVED_PREFIX_COLUMNS,
    DERIVED_PREFIX_COLUMNS_KEY,
    DERIVED_TEMPLATE_COLUMNS,
    DERIVED_TEMPLATE_COLUMNS_KEY,
    EMPTY_LIST_COLUMNS,
    EMPTY_LIST_COLUMNS_KEY,
    EMPTY_NULL_COLUMNS,
    EMPTY_NULL_COLUMNS_KEY,
    FILTERED_VALUE_PATTERNS_KEY,
    FILTERED_VALUES_KEY,
    MAPPED_COLUMNS_KEY,
    MISSING_REQUIRED_REASON,
    MULTI_ELEMENT_REASON,
    NON_CONSTANT_REASON,
    REQUIRED_COLUMNS_KEY,
    SELF_FORM_OF_REASON,
    SHAPE_CONSTANT_COLUMNS_KEY,
    SPARSE_COLUMN_REASON,
    SPARSE_COLUMNS_KEY,
    UNIFORM_LISTS_KEY,
    UNQUOTED_JSON_COLUMNS,
    UNQUOTED_JSON_COLUMNS_KEY,
    UNWRAPPED_LABELLED_KEY,
    UNWRAPPED_LIST_DEPTHS_KEY,
    UNWRAPPED_LISTS_KEY,
    UNWRAPPED_OBJECTS_KEY,
    CompactSenseIndexSpec,
    DerivedPrefixSpec,
    DerivedTemplateSpec,
    ShapeConstantSpec,
    TableSplit,
    collapse_uniform_row,
    compact_sense_index_cell,
    constant_columns_for,
    drop_columns,
    expand_columns,
    expand_labelled_columns,
    filter_row_values,
    filter_unwrapped_labelled,
    filter_unwrapped_objects,
    filtered_value_patterns_for,
    filtered_values_for,
    json_text,
    mapped_columns_for,
    missing_required_hits,
    non_constant_hits,
    required_columns_for,
    self_form_of_check_for,
    self_form_of_hits,
    shape_constant_columns_for,
    shape_constant_hits,
    singleton_columns_for,
    singleton_depths_for,
    sparse_columns_for,
    sparse_hits,
    spread_unwrapped_labelled,
    spread_unwrapped_objects,
    table_splits_for,
    uniform_list_columns_for,
    unwrap_row,
    unwrapped_labelled_for,
    unwrapped_objects_for,
)
from polmorfex.pipeline.source_words.constants import TSV_SUFFIX
from polmorfex.pipeline.source_words.dataclasses import (
    SourceWordsOptions,
    SourceWordsResult,
)
from polmorfex.pipeline.source_words.registry import RESHAPED
from polmorfex.pipeline.text_cleanup import (
    TEXT_CLEANUP_SPECS,
    TextCleanupSpec,
    TextCleanupStats,
    clean_text_row,
    clear_placeholders,
)
from polmorfex.pipeline.token_rows.constants import (
    SUMMARY_KEY as TOKEN_ROWS_KEY,
)
from polmorfex.pipeline.word_extraction import RawSource

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.source_words.reshape import Reshape
    from polmorfex.pipeline.types import Row


def table_rows(
    raw: RawSource,
    table: str,
    files: list[str],
    reshaped: Reshape | None,
) -> Iterator[tuple[str, Row]]:
    """Yield the rows of the ``table`` of ``files`` with a sample key.

    The rows of one record have the same key. If the rows are tokens,
    their ``sentence`` counts the records over all the ``files``.
    """
    if reshaped is None:
        for record in raw.records_in(table, files):
            raw_table = raw.files[record.file][table]
            if len(record.cells) != len(raw_table["columns"]):
                msg = (
                    f"Stage 00a row {record.number} of {raw.source}/{table}"
                    " has keys outside its columns"
                )
                raise ValueError(msg)
            yield f"{record.file}\t{record.number}", record.cells
        return
    first = raw.files[files[0]][table]
    split = reshaped.splitter(first["path"])
    columns = reshaped.columns(first)
    for number, record in enumerate(raw.records_in(table, files), start=1):
        key = f"{record.file}\t{record.number}"
        for row in reshaped.rows_for(record, number, split, columns):
            yield key, row


def partition_name(value: str) -> str:
    """Return the name of the table of the rows with a ``value``."""
    name = value.removesuffix(".xml")
    if not name or "/" in name or name.startswith("."):
        msg = f"Cannot name a Stage 00b table after {value!r}"
        raise ValueError(msg)
    return name


def open_writer(
    stack: ExitStack, target: Path, columns: list[str]
) -> SampledTsvWriter:
    """Open a ``SampledTsvWriter`` for ``target`` and its sample."""
    return SampledTsvWriter(
        stack,
        (target, target.with_name(f"sample_{target.name}")),
        columns,
        public_sources=0,
    )


def _prune_lifted_mappings(
    filtered: dict[str, Any], omitted: set[str]
) -> None:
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
    if TOKEN_ROWS_KEY in filtered:
        tokens = filtered[TOKEN_ROWS_KEY]
        filtered[TOKEN_ROWS_KEY] = {
            **tokens,
            "columns": drop_columns(tokens["columns"], sparse),
            "positions": drop_columns(tokens["positions"], sparse),
        }
    _prune_lifted_mappings(filtered, omitted)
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


def deferred_summary(
    root: Path,
    writer: SampledTsvWriter,
    columns: tuple[list[str], list[str]],
    reasons: dict[str, int],
    by_columns: dict[str, int],
) -> dict[str, Any]:
    """Return the summary dictionary of one deferred table."""
    all_columns, json_columns = columns
    entry = writer.summary(root)
    entry["columns"] = [*all_columns, *DEFER_METADATA_COLUMNS]
    entry["json_columns"] = list(json_columns)
    entry["reasons"] = dict(sorted(reasons.items()))
    entry["by_columns"] = dict(sorted(by_columns.items()))
    return entry


def deferred_forms_summary(
    root: Path,
    writer: SampledTsvWriter,
    reasons: dict[str, int],
    affected_rows: int,
) -> dict[str, Any]:
    """Return the summary dictionary of a deferred-forms table."""
    entry = writer.summary(root)
    entry["columns"] = list(DEFERRED_FORM_COLUMNS)
    entry["json_columns"] = list(DEFERRED_FORM_JSON_COLUMNS)
    entry["affected_rows"] = affected_rows
    entry["reasons"] = dict(sorted(reasons.items()))
    return entry


def dictionary_summary(
    root: Path,
    writer: SampledTsvWriter,
    spec: DictionaryColumnSpec,
) -> dict[str, Any]:
    """Return the summary dictionary of a lookup-dictionary table."""
    val_col = spec.dict_value_column
    entry = writer.summary(root)
    entry["columns"] = [spec.key_column, val_col]
    entry["json_columns"] = [val_col]
    entry["key_column"] = spec.key_column
    entry["value_column"] = val_col
    if spec.element_wise:
        entry["element_wise"] = True
    if spec.sort_element_ids:
        entry["sorted"] = True
    if spec.implicit_tag:
        entry["implicit_tag"] = spec.implicit_tag
    if spec.sorted_list:
        entry["sorted"] = True
    if spec.dedup_slot_tags:
        entry["dedup_slot_tags"] = True
    return entry


def companion_summary(
    root: Path,
    writer: SampledTsvWriter | None,
    spec: CompanionTableSpec,
    value_columns: tuple[str, ...],
    split_ids: dict[str, SplitIdSpec] | None = None,
) -> dict[str, Any]:
    """Return the summary dictionary of a companion TSV table."""
    entry: dict[str, Any] = {}
    splits = split_ids or {}
    if writer is not None:
        entry = writer.summary(root)
        if spec.long_field_column and spec.long_format_column:
            raw_cols = [
                spec.key_column,
                spec.long_field_column,
                spec.long_format_column,
            ]
            raw_json = [spec.long_format_column]
        elif spec.long_format_column:
            raw_cols = [spec.key_column, spec.long_format_column]
            raw_json = [
                *(
                    [spec.key_column]
                    if spec.key_column not in ROW_KEY_COLUMNS
                    else []
                ),
                spec.long_format_column,
            ]
        else:
            raw_cols = [
                spec.key_column,
                *spec.context_columns,
                *value_columns,
            ]
            raw_json = [
                *(
                    [spec.key_column]
                    if spec.key_column not in ROW_KEY_COLUMNS
                    else []
                ),
                *spec.context_columns,
                *value_columns,
            ]
        entry["columns"] = expand_column_names(raw_cols, splits)
        entry["json_columns"] = expand_column_names(raw_json, splits)
        if comp_split := split_id_metadata(raw_cols, splits):
            entry[SPLIT_ID_COLUMNS_KEY] = comp_split
    entry["key_column"] = spec.key_column
    entry["value_columns"] = list(value_columns)
    if spec.long_field_column:
        entry["long_field_column"] = spec.long_field_column
    if spec.long_format_column:
        entry["long_format_column"] = spec.long_format_column
    if spec.default_value:
        entry["default_value"] = spec.default_value
    return entry


def etymology_nodes_summary(
    root: Path,
    writer: SampledTsvWriter,
    affected_rows: int,
    *,
    drop_template_index: bool = False,
) -> dict[str, Any]:
    """Return the summary dictionary of ``etymology_nodes.tsv``."""
    entry = writer.summary(root)
    cols = list(ETYMOLOGY_NODE_COLUMNS)
    if drop_template_index:
        cols.remove("template_index")
        entry["default_template_index"] = 0
    entry["columns"] = cols
    entry["json_columns"] = list(ETYMOLOGY_NODE_JSON_COLUMNS)
    entry["affected_rows"] = affected_rows
    return entry


def etymology_links_summary(
    root: Path,
    writer: SampledTsvWriter,
    affected_rows: int,
) -> dict[str, Any]:
    """Return the summary dictionary of ``etymology_links.tsv``."""
    entry = writer.summary(root)
    entry["columns"] = list(ETYMOLOGY_LINK_COLUMNS)
    entry["json_columns"] = list(ETYMOLOGY_LINK_JSON_COLUMNS)
    entry["affected_rows"] = affected_rows
    return entry


def form_headers_summary(
    root: Path,
    writer: SampledTsvWriter | None,
    rule: FormHeaderRule,
    counts: tuple[int, int],
) -> dict[str, Any]:
    """Return the summary dictionary of ``form_table_headers``."""
    affected_rows, standard_rows = counts
    entry: dict[str, Any] = {}
    if writer is not None:
        entry = writer.summary(root)
        entry["columns"] = list(FORM_HEADER_COLUMNS)
        entry["json_columns"] = list(FORM_HEADER_JSON_COLUMNS)
        entry["affected_rows"] = affected_rows
    entry["standard_rows"] = standard_rows
    entry["default_rule"] = default_rule_summary(rule)
    return entry


@dataclass(slots=True)
class TableWriters:
    """Active and deferred TSV writers for one Stage 00b table."""

    root: Path
    source: str
    columns: list[str]
    active_columns: list[str]
    json_columns: list[str]
    unwrapped: tuple[str, ...]
    unwrapped_depths: dict[str, int]
    unwrapped_objs: dict[str, tuple[str, ...]]
    unwrapped_labelled: dict[str, tuple[str, ...]]
    sparse: tuple[str, ...]
    required: tuple[str, ...]
    self_form_of: tuple[str, str] | None
    constants: dict[str, str]
    mapped: dict[str, str]
    derived_prefixes: dict[str, DerivedPrefixSpec]
    derived_templates: dict[str, DerivedTemplateSpec]
    compact_bools: tuple[str, ...]
    unquoted_json: tuple[str, ...]
    shape_constants: dict[str, ShapeConstantSpec]
    filtered_values: dict[str, frozenset[str]]
    filtered_patterns: dict[str, tuple[re.Pattern[str], ...]]
    uniform_lists: tuple[str, ...]
    form_deferral: FormDeferralRule | None
    form_header_rule: FormHeaderRule | None
    forms_source_rule: FormsSourceRule | None
    forms_sense_index_rule: FormsSenseIndexRule | None
    compact_sense_index: CompactSenseIndexSpec | None
    derived_head_rules: dict[str, DerivedHeadRule]
    template_filters: tuple[TemplateFilterRule, ...]
    clean_etymology: bool
    clean_related: bool
    clean_pl_forms: bool
    clean_pl_etymology: bool
    plwn_writer: PlWordNetSynsetWriter | PlWordNetEntryWriter | None
    text_cleanup: TextCleanupSpec | None
    dedup_groups: dict[str, tuple[str, ...]]
    deduplicate_rows: bool
    companions: tuple[tuple[CompanionTableSpec, tuple[str, ...]], ...]
    dictionary_specs: tuple[DictionaryColumnSpec, ...]
    split_ids: dict[str, SplitIdSpec]
    splits: dict[str, TableSplit]
    public: bool
    active: dict[str, SampledTsvWriter]
    deferred: dict[str, SampledTsvWriter]
    deferred_by_reason: dict[str, dict[str, int]]
    deferred_by_cols: dict[str, dict[str, int]]
    deferred_forms: dict[str, SampledTsvWriter]
    deferred_forms_reasons: dict[str, dict[str, int]]
    deferred_forms_rows: dict[str, int]
    form_headers: dict[str, SampledTsvWriter]
    form_headers_rows: dict[str, int]
    form_headers_standard: dict[str, int]
    forms_source_exc_writers: dict[str, SampledTsvWriter]
    forms_source_matched: dict[str, int]
    forms_si_exc_writers: dict[str, SampledTsvWriter]
    forms_si_matched: dict[str, int]
    head_exc_writers: dict[str, SampledTsvWriter]
    head_matched: dict[str, int]
    dedup_removed: dict[tuple[str, str], int]
    dedup_affected: dict[tuple[str, str], int]
    tmpl_filtered_removed: dict[tuple[str, str], int]
    tmpl_filtered_affected: dict[tuple[str, str], int]
    etymology_nodes: dict[str, SampledTsvWriter]
    etymology_nodes_rows: dict[str, int]
    etymology_nodes_paths: dict[str, Path]
    etymology_nodes_multi_tmpl: dict[str, bool]
    etymology_links: dict[str, SampledTsvWriter]
    etymology_links_rows: dict[str, int]
    related_writers: dict[str, SampledTsvWriter]
    related_rows_count: dict[str, int]
    related_tags_writers: dict[str, SampledTsvWriter]
    related_tags_ids: dict[str, dict[str, str]]
    related_colloc_writers: dict[str, SampledTsvWriter]
    related_colloc_affected: dict[str, int]
    related_colloc_items: dict[str, int]
    related_notes: dict[str, RelatedNotes]
    pl_form_stats: dict[str, PlFormCleanupStats]
    pl_ety_writers: dict[str, SampledTsvWriter]
    pl_ety_rows: dict[str, int]
    pl_ety_link_writers: dict[str, SampledTsvWriter]
    pl_ety_link_rows: dict[str, int]
    text_cleanup_stats: dict[str, TextCleanupStats]
    seen_rows: dict[str, set[tuple[str, ...]]]
    dropped_dup_rows: dict[str, int]
    companion_writers: dict[tuple[str, str], SampledTsvWriter]
    dict_writers: dict[tuple[str, str], SampledTsvWriter]
    dict_ids: dict[tuple[str, str], dict[str, str]]
    mapped_values: dict[tuple[str, str], dict[str, str]]

    def _deferral_trigger(
        self, processed: dict[str, str]
    ) -> tuple[str, tuple[str, ...]]:
        """Return ``(reason, columns)`` if ``processed`` must defer."""
        checks = (
            (SPARSE_COLUMN_REASON, sparse_hits(processed, self.sparse)),
            (
                MISSING_REQUIRED_REASON,
                missing_required_hits(processed, self.required),
            ),
            (
                NON_CONSTANT_REASON,
                non_constant_hits(processed, self.constants),
            ),
            (
                NON_CONSTANT_REASON,
                shape_constant_hits(processed, self.shape_constants),
            ),
            (
                SELF_FORM_OF_REASON,
                self_form_of_hits(processed, self.self_form_of),
            ),
        )
        for reason, hits in checks:
            if hits:
                return reason, hits
        return "", ()

    def _prepare_row(
        self, row: dict[str, str]
    ) -> tuple[dict[str, str], str, tuple[str, ...]]:
        """Unwrap, spread objects, and check for deferral triggers."""
        processed, multi_cols = unwrap_row(
            row, self.unwrapped, self.unwrapped_depths
        )
        if multi_cols:
            return row, MULTI_ELEMENT_REASON, multi_cols
        if self.unwrapped_objs:
            processed = spread_unwrapped_objects(
                processed, self.unwrapped_objs
            )
        if self.unwrapped_labelled:
            processed = spread_unwrapped_labelled(
                processed, self.unwrapped_labelled
            )
        reason, defer_cols = self._deferral_trigger(processed)
        if not defer_cols and self.text_cleanup is not None:
            processed, _ = clear_placeholders(processed, self.text_cleanup)
        matched_split = None if defer_cols else self._matching_split(processed)
        if matched_split is not None:
            split_consts = dict(matched_split.constant_columns)
            bad_const = non_constant_hits(processed, split_consts)
            if bad_const:
                processed, reason, defer_cols = (
                    row,
                    NON_CONSTANT_REASON,
                    bad_const,
                )
        if defer_cols:
            return row, reason, defer_cols
        if self.filtered_values or self.filtered_patterns:
            processed = filter_row_values(
                processed, self.filtered_values, self.filtered_patterns
            )
        return processed, "", ()

    def _matching_split(self, row: dict[str, str]) -> TableSplit | None:
        """Return the first matching split rule for ``row``, if any."""
        for spec in self.splits.values():
            if spec.matches(row):
                return spec
        return None

    def _sidecar_name(self, part: str, base_name: str) -> str:
        """Prefix sidecar filename for split sub-tables."""
        if part in self.splits:
            return f"{part}_{base_name}"
        return base_name

    def _part_has_col(self, part: str, col: str) -> bool:
        """Return whether ``col`` belongs to ``part`` before drops."""
        if col not in self.active_columns:
            return False
        if split := self.splits.get(part):
            return col not in split.empty_columns
        return True

    def _companions_for(
        self, part: str
    ) -> tuple[tuple[CompanionTableSpec, tuple[str, ...]], ...]:
        """Return companion table specs applicable to ``part``."""
        if part in self.splits:
            return tuple(
                item for item in self.companions if item[0].table_part == part
            )
        return tuple(
            item for item in self.companions if not item[0].table_part
        )

    def _constants_for(self, part: str) -> dict[str, str]:
        """Return constant columns applicable to ``part``."""
        merged = dict(self.constants)
        if split := self.splits.get(part):
            merged.update(split.constant_columns)
        return merged

    def _dict_specs_for(self, part: str) -> tuple[DictionaryColumnSpec, ...]:
        """Return dictionary specs applicable to ``part``."""
        if part in self.splits:
            return tuple(
                s
                for s in self.dictionary_specs
                if s.table_part == part or s.share_with_splits
            )
        return tuple(s for s in self.dictionary_specs if not s.table_part)

    def _derived_head_cols_for(self, part: str) -> tuple[str, ...]:
        """Return omitted derived head-template columns."""
        if rule := self.derived_head_rules.get(part):
            return rule.columns
        return ()

    def _columns_for(self, part: str) -> list[str]:
        """Return active TSV columns for ``part``."""
        dropped: list[str] = []
        if self.forms_source_rule and self._part_has_col(
            part, self.forms_source_rule.source_column
        ):
            dropped.append(self.forms_source_rule.source_column)
        if self.forms_sense_index_rule and self._part_has_col(
            part, self.forms_sense_index_rule.target_column
        ):
            dropped.append(self.forms_sense_index_rule.target_column)
        if self.clean_etymology and self._part_has_col(
            part, "etymology_links"
        ):
            dropped.append("etymology_links")
        if self.clean_related:
            dropped.extend(
                col
                for col in RELATED_SOURCE_COLUMNS
                if self._part_has_col(part, col)
            )
        if self.clean_pl_etymology:
            dropped.extend(
                col
                for col in ("etymology_texts", "etymology_links")
                if self._part_has_col(part, col)
            )
        if split := self.splits.get(part):
            comp_cols = tuple(
                col for _, cols in self._companions_for(part) for col in cols
            )
            const_cols = tuple(col for col, _ in split.constant_columns)
            derived_cols = self._derived_head_cols_for(part)
            cols = drop_columns(
                self.active_columns,
                (
                    *split.empty_columns,
                    *comp_cols,
                    *const_cols,
                    *derived_cols,
                    *dropped,
                ),
            )
            if split.column_order:
                present = set(cols)
                ordered = [c for c in split.column_order if c in present]
                ordered_set = set(ordered)
                ordered.extend(c for c in cols if c not in ordered_set)
                return ordered
            return cols
        if dropped:
            return drop_columns(self.active_columns, tuple(dropped))
        return self.active_columns

    def _omitted_for(self, part: str) -> tuple[str, ...]:
        """Return all omitted columns for ``part``."""
        if split := self.splits.get(part):
            return (*self.sparse, *split.empty_columns)
        return self.sparse

    def _plwn_columns(self) -> list[str]:
        """Return physical header columns when normalizing plWordNet."""
        if isinstance(self.plwn_writer, PlWordNetSynsetWriter):
            return list(PLWN_SYNSET_COLUMNS)
        return list(PLWN_ENTRY_COLUMNS)

    def write(
        self,
        stack: ExitStack,
        part: str,
        target: Path,
        row: Row,
        key: str,
    ) -> None:
        """Write one row to the active or deferred table."""
        if self.deduplicate_rows and self._is_duplicate_row(part, row):
            return
        words = row_words(self.source, row, self.json_columns)
        word = sample_key(words, row.get("id") or key)
        sampled = (
            in_sample(words)
            if words
            else in_canary_sample(word, SAMPLE_MODULUS)
        )
        processed, reason, defer_cols = self._prepare_row(row)
        ety_nodes: tuple[EtymologyNode, ...] = ()
        if not defer_cols:
            ety_nodes, bad_ety = self._check_etymology(processed)
            if bad_ety:
                processed, reason, defer_cols = (
                    row,
                    UNPARSABLE_ETYMOLOGY_REASON,
                    bad_ety,
                )
        if not defer_cols:
            self._validate_derived_prefixes(processed)
            if bad_mapped := self._check_mapped_for_row(part, processed):
                processed, reason, defer_cols = (
                    row,
                    AMBIGUOUS_MAPPED_REASON,
                    bad_mapped,
                )
        if defer_cols:
            self._write_deferred(
                stack,
                (part, target),
                (processed, reason, defer_cols),
                (sampled, word),
            )
            return
        active_part = part
        active_target = target
        if matched_split := self._matching_split(processed):
            active_part = matched_split.table_name
            active_target = target.with_name(f"{active_part}{TSV_SUFFIX}")
        part_cols = self._columns_for(active_part)
        if active_part not in self.active:
            cols_hdr = (
                self._plwn_columns()
                if self.plwn_writer is not None
                else expand_column_names(part_cols, self.split_ids)
            )
            self.active[active_part] = open_writer(
                stack,
                active_target,
                cols_hdr,
            )
        writer = self.active[active_part]
        self._count_placeholders(active_part, row, part_cols)
        processed = self._transform_active_row(
            stack,
            (part, active_part, active_target),
            (writer.rows + 1, processed, part_cols),
            (sampled, word),
        )
        if ety_nodes and self._part_has_col(
            active_part, "etymology_templates.name"
        ):
            self._write_etymology_nodes(
                stack,
                (active_part, active_target),
                (writer.rows + 1, ety_nodes),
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
            else expand_row_values(part_cols, processed, self.split_ids)
        )
        writer.write_public(
            values,
            self._public_row(writer, values),
            sampled=sampled,
            key=word,
        )

    def _is_duplicate_row(self, part: str, row: Row) -> bool:
        """Return whether an identical row was seen for ``part``."""
        sig = tuple(row[col] for col in self.columns)
        seen = self.seen_rows.setdefault(part, set())
        if sig in seen:
            self.dropped_dup_rows[part] = (
                self.dropped_dup_rows.get(part, 0) + 1
            )
            return True
        seen.add(sig)
        return False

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
        if self.form_deferral and self._part_has_col(
            active_part, "forms.form"
        ):
            processed, deferred_items = split_deferred_forms(
                processed, self.form_deferral
            )
            if deferred_items:
                df_writer = self._deferred_forms_writer(
                    stack, active_part, active_target, self.form_deferral
                )
                self._write_deferred_forms(
                    df_writer,
                    active_part,
                    (record_row, processed, deferred_items),
                    sampling,
                )
        part_cols_set = set(part_cols)
        if self.form_header_rule and self._part_has_col(
            active_part, "forms.form"
        ):
            processed = self._extract_form_headers(
                stack,
                (active_part, active_target),
                (record_row, processed),
                sampling,
            )
        if self.template_filters:
            processed = self._filter_templates(
                active_part, processed, part_cols_set
            )
        if (
            self.clean_etymology
            and "etymology_templates.name" in part_cols_set
        ):
            processed = self._clean_etymology_active(active_part, processed)
        processed = self._clean_pl_forms(active_part, processed)
        if self.dedup_groups:
            processed = self._deduplicate_lists(
                active_part, processed, part_cols_set
            )
        if self.uniform_lists:
            processed = collapse_uniform_row(processed, self.uniform_lists)
        if self.forms_source_rule and self._part_has_col(
            active_part, self.forms_source_rule.source_column
        ):
            self._extract_forms_source(
                stack,
                (active_part, active_target),
                (record_row, processed),
                sampling,
            )
        self._extract_forms_sense_index(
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
        self._compact_sense_index_cell(processed, part_cols_set)
        self._extract_derived_heads(
            stack,
            (active_part, active_target),
            (record_row, processed),
            sampling,
        )
        self._clear_null_cells(processed, part_cols_set)
        self._compact_scalars(processed, part_cols_set)
        processed = self._apply_text_cleanup(
            active_part, processed, part_cols_set
        )
        if self.dictionary_specs:
            processed = self._encode_dictionaries(
                stack, active_part, active_target, processed, part_cols_set
            )
        self._write_etymology_links(
            stack,
            (part, active_part, active_target),
            (record_row, processed.get("etymology_links", "")),
            sampling,
        )
        self._write_companions(
            stack,
            (active_part, active_target),
            (record_row, processed),
            sampling,
        )
        return processed

    def _count_placeholders(
        self, active_part: str, row: Row, part_cols: list[str]
    ) -> None:
        """Count exact placeholder cells replaced in ``active_part``."""
        spec = self.text_cleanup
        if spec is None or not spec.placeholder:
            return
        ph_cols = set(spec.placeholder_columns) & set(part_cols)
        ph_count = sum(
            1 for col in ph_cols if row.get(col) == spec.placeholder
        )
        if ph_count:
            self.text_cleanup_stats.setdefault(
                active_part, TextCleanupStats()
            ).placeholders_cleared += ph_count

    def _apply_text_cleanup(
        self, active_part: str, row: dict[str, str], part_cols: set[str]
    ) -> dict[str, str]:
        """Run configured text cleanup and accumulate stats."""
        if self.text_cleanup is None:
            return row
        comp_cols = {
            col
            for _, cols in self._companions_for(active_part)
            for col in cols
        }
        updated, text_stats = clean_text_row(
            row,
            self.text_cleanup,
            part_cols | comp_cols,
            json_cols=set(self.json_columns),
        )
        self.text_cleanup_stats.setdefault(
            active_part, TextCleanupStats()
        ).merge(text_stats)
        return updated

    def _compact_scalars(
        self, row: dict[str, str], part_cols: set[str]
    ) -> None:
        """Compact boolean flags and unquote scalar JSON strings."""
        for col in self.compact_bools:
            if col not in part_cols:
                continue
            val = row.get(col, "")
            if val == "false":
                row[col] = ""
            elif val == "true":
                row[col] = "1"
            elif val:
                msg = f"Expected boolean JSON cell in {col!r}, got {val!r}"
                raise ValueError(msg)
        for col in self.unquoted_json:
            if col not in part_cols:
                continue
            val = row.get(col, "")
            if not val:
                continue
            parsed = json.loads(val)
            if not isinstance(parsed, str):
                msg = f"Expected string JSON cell in {col!r}, got {parsed!r}"
                raise TypeError(msg)
            row[col] = escape(parsed)

    def _clear_null_cells(
        self, row: dict[str, str], part_cols: set[str]
    ) -> None:
        """Replace JSON ``"null"``/``"[]"`` with ``""`` per config."""
        for col in EMPTY_NULL_COLUMNS.get(self.source, ()):
            if col in part_cols and row.get(col) == "null":
                row[col] = ""
        for col in EMPTY_LIST_COLUMNS.get(self.source, ()):
            if col in part_cols and row.get(col) == "[]":
                row[col] = ""

    def _clean_etymology_active(
        self, part: str, row: dict[str, str]
    ) -> dict[str, str]:
        """Clean etymology args and count collapsed duplicates."""
        before_names = row.get("etymology_templates.name", "")
        before_count = len(json.loads(before_names)) if before_names else 0
        updated, _, _ = clean_etymology_row(row)
        after_names = updated.get("etymology_templates.name", "")
        after_count = len(json.loads(after_names)) if after_names else 0
        if removed_dups := before_count - after_count:
            dkey = (part, "etymology_templates")
            self.dedup_removed[dkey] = (
                self.dedup_removed.get(dkey, 0) + removed_dups
            )
            self.dedup_affected[dkey] = self.dedup_affected.get(dkey, 0) + 1
        return strip_ety_template_args(updated)

    def _write_companions(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> None:
        """Write split companion columns linked by row or key."""
        part, active_target = location
        record_row, processed = record
        sampled, key = sampling
        for spec, val_cols in self._companions_for(part):
            empty_vals = {"", spec.default_value}
            if not any(
                processed.get(col, "") not in empty_vals for col in val_cols
            ):
                continue
            wkey = (part, spec.table_name)
            if spec.long_field_column and spec.long_format_column:
                self._write_long_field_companion(
                    stack,
                    (part, active_target, spec, val_cols),
                    (record_row, processed),
                    sampling,
                )
                continue
            if spec.long_format_column:
                val_col = val_cols[0]
                raw_items = processed.get(val_col, "")
                items = json.loads(raw_items) if raw_items else []
                if not items:
                    continue
                comp_cols = [spec.key_column, spec.long_format_column]
                if wkey not in self.companion_writers:
                    target = active_target.with_name(
                        f"{spec.table_name}{TSV_SUFFIX}"
                    )
                    self.companion_writers[wkey] = open_writer(
                        stack,
                        target,
                        expand_column_names(comp_cols, self.split_ids),
                    )
                writer = self.companion_writers[wkey]
                row_key = (
                    str(record_row)
                    if spec.key_column in ROW_KEY_COLUMNS
                    else processed.get(spec.key_column, "")
                )
                for item in items:
                    pair = (row_key, json_text(item))
                    writer.write_public(
                        pair,
                        self._public_row(writer, pair),
                        sampled=sampled,
                        key=key,
                    )
                continue
            comp_cols = [spec.key_column, *spec.context_columns, *val_cols]
            if wkey not in self.companion_writers:
                target = active_target.with_name(
                    f"{spec.table_name}{TSV_SUFFIX}"
                )
                self.companion_writers[wkey] = open_writer(
                    stack,
                    target,
                    expand_column_names(comp_cols, self.split_ids),
                )
            writer = self.companion_writers[wkey]
            row_key = (
                str(record_row)
                if spec.key_column in ROW_KEY_COLUMNS
                else processed.get(spec.key_column, "")
            )
            comp_row = {
                spec.key_column: row_key,
                **{c: processed.get(c, "") for c in spec.context_columns},
                **{c: processed.get(c, "") for c in val_cols},
            }
            values = expand_row_values(comp_cols, comp_row, self.split_ids)
            writer.write_public(
                values,
                self._public_row(writer, values),
                sampled=sampled,
                key=key,
            )

    def _write_long_field_companion(
        self,
        stack: ExitStack,
        config: tuple[str, Path, CompanionTableSpec, tuple[str, ...]],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> None:
        """Write non-empty cells as ``(key, field, value)`` rows."""
        part, active_target, spec, val_cols = config
        record_row, processed = record
        sampled, key = sampling
        wkey = (part, spec.table_name)
        empty_vals = {"", spec.default_value}
        row_key = (
            str(record_row)
            if spec.key_column in ROW_KEY_COLUMNS
            else processed.get(spec.key_column, "")
        )
        comp_cols = [
            spec.key_column,
            spec.long_field_column,
            spec.long_format_column,
        ]
        for col in val_cols:
            cell = processed.get(col, "")
            if cell in empty_vals:
                continue
            if wkey not in self.companion_writers:
                target = active_target.with_name(
                    f"{spec.table_name}{TSV_SUFFIX}"
                )
                self.companion_writers[wkey] = open_writer(
                    stack, target, comp_cols
                )
            writer = self.companion_writers[wkey]
            triple = (row_key, col, cell)
            writer.write_public(
                triple,
                self._public_row(writer, triple),
                sampled=sampled,
                key=key,
            )

    def _write_deferred(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[dict[str, str], str, tuple[str, ...]],
        sampling: tuple[bool, str],
    ) -> None:
        """Write one deferred row with its reason and columns."""
        part, target = location
        processed, reason, defer_cols = payload
        sampled, word = sampling
        if part not in self.active:
            cols_hdr = (
                self._plwn_columns()
                if self.plwn_writer is not None
                else expand_column_names(
                    self._columns_for(part), self.split_ids
                )
            )
            self.active[part] = open_writer(stack, target, cols_hdr)
        if part not in self.deferred:
            deferred_target = (
                self.root / DEFERRED_DIRNAME / target.relative_to(self.root)
            )
            self.deferred[part] = open_writer(
                stack,
                deferred_target,
                [*self.columns, *DEFER_METADATA_COLUMNS],
            )
        cols_text = ",".join(defer_cols)
        values = (
            *(processed[column] for column in self.columns),
            reason,
            cols_text,
        )
        writer = self.deferred[part]
        writer.write_public(
            values,
            self._public_row(writer, values),
            sampled=sampled,
            key=word,
        )
        reason_counts = self.deferred_by_reason.setdefault(part, {})
        reason_counts[reason] = reason_counts.get(reason, 0) + 1
        col_counts = self.deferred_by_cols.setdefault(part, {})
        col_counts[cols_text] = col_counts.get(cols_text, 0) + 1

    def _validate_derived_prefixes(self, processed: dict[str, str]) -> None:
        """Raise if a derived-prefix column violates its rule."""
        for target_col, spec in self.derived_prefixes.items():
            src_val = processed.get(spec.source, "")
            tgt_val = processed.get(target_col, "")
            if not src_val:
                if tgt_val:
                    msg = f"Unexpected {target_col!r}={tgt_val!r}"
                    raise ValueError(msg)
                continue
            expected = json_text(
                str(json.loads(src_val)).split(spec.separator, 1)[0]
            )
            if tgt_val != expected:
                msg = (
                    f"Derived prefix invariant failed for {target_col!r}: "
                    f"got {tgt_val!r}, expected {expected!r}"
                )
                raise ValueError(msg)
        for target_col, tmpl in self.derived_templates.items():
            src_val = processed.get(tmpl.source, "")
            tgt_val = processed.get(target_col, "")
            expected = f"{tmpl.prefix}{src_val}" if src_val else ""
            if tgt_val != expected:
                msg = (
                    f"Derived template invariant failed for {target_col!r}: "
                    f"got {tgt_val!r}, expected {expected!r}"
                )
                raise ValueError(msg)

    def _check_mapped_for_row(
        self, part: str, processed: dict[str, str]
    ) -> tuple[str, ...]:
        """Record mapped values for the row's target table part."""
        if not self.mapped:
            return ()
        matched_split = self._matching_split(processed)
        hint = matched_split.table_name if matched_split else part
        return self._record_mapped(hint, processed)

    def _record_mapped(
        self, part: str, row: dict[str, str]
    ) -> tuple[str, ...]:
        """Record ``source -> target`` pairs or report conflicts."""
        conflicts: list[str] = []
        pending: list[tuple[tuple[str, str], str, str]] = []
        for target, src in self.mapped.items():
            src_val = row.get(src, "")
            tgt_val = row.get(target, "")
            if not src_val:
                if tgt_val:
                    conflicts.append(target)
                continue
            key = (part, target)
            mapping = self.mapped_values.get(key)
            if mapping is not None and src_val in mapping:
                if mapping[src_val] != tgt_val:
                    conflicts.append(target)
            else:
                pending.append((key, src_val, tgt_val))
        if conflicts:
            return tuple(conflicts)
        for key, src_val, tgt_val in pending:
            self.mapped_values.setdefault(key, {})[src_val] = tgt_val
        return ()

    def _check_etymology(
        self, row: dict[str, str]
    ) -> tuple[tuple[EtymologyNode, ...], tuple[str, ...]]:
        """Parse etymology args and return extracted nodes or errors."""
        if not self.clean_etymology:
            return (), ()
        temp_row = row
        for rule in self.template_filters:
            temp_row, _ = filter_template_group(temp_row, rule)
        _, nodes, bad = clean_etymology_row(temp_row)
        return nodes, bad

    def _write_etymology_nodes(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[int, tuple[EtymologyNode, ...]],
        sampling: tuple[bool, str],
    ) -> None:
        """Stream structured etymology nodes to ``etymology_nodes``."""
        part, active_target = location
        record_row, nodes = payload
        sampled, key = sampling
        if part not in self.etymology_nodes:
            fname = self._sidecar_name(part, f"etymology_nodes{TSV_SUFFIX}")
            target = active_target.with_name(fname)
            self.etymology_nodes[part] = open_writer(
                stack, target, list(ETYMOLOGY_NODE_COLUMNS)
            )
            self.etymology_nodes_paths[part] = target
        writer = self.etymology_nodes[part]
        self.etymology_nodes_rows[part] = (
            self.etymology_nodes_rows.get(part, 0) + 1
        )
        for node in nodes:
            if node.template_index != 0:
                self.etymology_nodes_multi_tmpl[part] = True
            values = node.to_cells(record_row)
            writer.write_public(
                values,
                self._public_row(writer, values),
                sampled=sampled,
                key=key,
            )

    def _write_etymology_links(
        self,
        stack: ExitStack,
        location: tuple[str, str, Path],
        payload: tuple[int, str],
        sampling: tuple[bool, str],
    ) -> None:
        """Stream extracted ``etymology_links`` to relational TSV."""
        _main_part, part, active_target = location
        if not (
            self.clean_etymology
            and self._part_has_col(part, "etymology_links")
        ):
            return
        record_row, cell = payload
        link_rows = extract_etymology_links(cell)
        if not link_rows:
            return
        sampled, key = sampling
        if part not in self.etymology_links:
            fname = self._sidecar_name(part, f"etymology_links{TSV_SUFFIX}")
            target = active_target.with_name(fname)
            self.etymology_links[part] = open_writer(
                stack, target, list(ETYMOLOGY_LINK_COLUMNS)
            )
        writer = self.etymology_links[part]
        self.etymology_links_rows[part] = (
            self.etymology_links_rows.get(part, 0) + 1
        )
        for link in link_rows:
            values = link.to_cells(record_row)
            writer.write_public(
                values,
                self._public_row(writer, values),
                sampled=sampled,
                key=key,
            )

    def _filter_templates(
        self, part: str, row: dict[str, str], part_cols: set[str]
    ) -> dict[str, str]:
        """Remove auxiliary templates across synchronized columns."""
        updated = row
        for rule in self.template_filters:
            if not set(rule.columns) <= part_cols:
                continue
            updated, removed = filter_template_group(updated, rule)
            if removed:
                key = (part, rule.group)
                self.tmpl_filtered_removed[key] = (
                    self.tmpl_filtered_removed.get(key, 0) + removed
                )
                self.tmpl_filtered_affected[key] = (
                    self.tmpl_filtered_affected.get(key, 0) + 1
                )
        return updated

    def _deduplicate_lists(
        self, part: str, row: dict[str, str], part_cols: set[str]
    ) -> dict[str, str]:
        """Deduplicate configured list groups in ``part_cols``."""
        comp_cols = {
            col for _, cols in self._companions_for(part) for col in cols
        }
        available = part_cols | comp_cols
        if self.clean_etymology and "etymology_links" in self.active_columns:
            available.add("etymology_links")
        if self.forms_sense_index_rule and self._part_has_col(
            part, self.forms_sense_index_rule.target_column
        ):
            available.add(self.forms_sense_index_rule.target_column)
        if self.clean_related:
            available.update(RELATED_SOURCE_COLUMNS)
        if self.clean_pl_etymology:
            available.add("etymology_links")
        active_groups = {
            group: cols
            for group, cols in self.dedup_groups.items()
            if set(cols) <= available
            and not (self.clean_etymology and group == "etymology_templates")
        }
        if not active_groups:
            return row
        updated, removed = deduplicate_row_lists(row, active_groups)
        for group, count in removed.items():
            key = (part, group)
            self.dedup_removed[key] = self.dedup_removed.get(key, 0) + count
            self.dedup_affected[key] = self.dedup_affected.get(key, 0) + 1
        return updated

    def _dict_key(
        self, part: str, spec: DictionaryColumnSpec
    ) -> tuple[str, str]:
        """Return writer/ID map key for ``spec`` in ``part``."""
        if spec.share_with_splits:
            return ("", spec.column)
        return (part, spec.column)

    def _intern_dict_value(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        spec: DictionaryColumnSpec,
        encoded_val: str,
    ) -> str:
        """Return or assign a deterministic ID for ``encoded_val``."""
        part, active_target = location
        key = self._dict_key(part, spec)
        mapping = self.dict_ids.setdefault(key, {})
        item_id = mapping.get(encoded_val)
        if item_id is not None:
            return item_id
        item_id = str(len(mapping) + 1)
        mapping[encoded_val] = item_id
        if key not in self.dict_writers:
            dict_target = active_target.with_name(
                f"{spec.table_name}{TSV_SUFFIX}"
            )
            self.dict_writers[key] = open_writer(
                stack, dict_target, [spec.key_column, spec.dict_value_column]
            )
        dict_writer = self.dict_writers[key]
        pair = (item_id, encoded_val)
        dict_writer.write_public(
            pair,
            self._public_row(dict_writer, pair),
            sampled=True,
            key=item_id,
        )
        return item_id

    def _encode_dictionaries(
        self,
        stack: ExitStack,
        part: str,
        active_target: Path,
        row: dict[str, str],
        part_cols: set[str],
    ) -> dict[str, str]:
        """Replace dictionary-encoded cells with stable IDs."""
        updated = dict(row)
        location = (part, active_target)
        for spec in self._dict_specs_for(part):
            if spec.column not in part_cols:
                continue
            val = updated.get(spec.column, "")
            if not val:
                continue
            if spec.element_wise:
                items = json.loads(val)
                ids = [
                    int(
                        self._intern_dict_value(
                            stack, location, spec, json_text(item)
                        )
                    )
                    for item in items
                ]
                if spec.sort_element_ids:
                    ids.sort()
                updated[spec.column] = json_text(ids)
            else:
                encoded = val
                if spec.dedup_slot_tags:
                    encoded, _ = deduplicate_slot_tags(encoded)
                if spec.implicit_tag:
                    encoded = strip_implicit_tag(
                        encoded,
                        spec.implicit_tag,
                        sorted_list=spec.sorted_list,
                    )
                updated[spec.column] = self._intern_dict_value(
                    stack, location, spec, encoded
                )
        return updated

    def _extract_forms_source(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> None:
        """Validate ``forms.source`` rule and record exception rows."""
        rule = self.forms_source_rule
        if rule is None:
            return
        part, active_target = location
        record_row, row = record
        exc_cell, matched = extract_forms_source_exception(row, rule)
        if matched:
            self.forms_source_matched[part] = (
                self.forms_source_matched.get(part, 0) + 1
            )
            return
        if exc_cell is None:
            return
        if part not in self.forms_source_exc_writers:
            fname = self._sidecar_name(
                part, f"{rule.exceptions_table}{TSV_SUFFIX}"
            )
            target = active_target.with_name(fname)
            self.forms_source_exc_writers[part] = open_writer(
                stack, target, list(FORMS_SOURCE_EXCEPTION_COLUMNS)
            )
        writer = self.forms_source_exc_writers[part]
        sampled, key = sampling
        values = (str(record_row), exc_cell)
        writer.write_public(
            values,
            self._public_row(writer, values),
            sampled=sampled,
            key=key,
        )

    def _write_related(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> None:
        """Split ``related.*`` into clean and collocation tables."""
        if not self.clean_related:
            return
        part, active_target = location
        record_row, row = record
        related, collocations, notes = extract_related_rows(row)
        if not related and not collocations:
            return
        sampled, key = sampling
        acc = self.related_notes.setdefault(part, RelatedNotes())
        acc.zob_prefix += notes.zob_prefix
        acc.por_prefix += notes.por_prefix
        acc.self_references += notes.self_references
        if related:
            if part not in self.related_writers:
                target = active_target.with_name(
                    self._sidecar_name(part, f"related{TSV_SUFFIX}")
                )
                self.related_writers[part] = open_writer(
                    stack, target, list(RELATED_COLUMNS)
                )
            rel_writer = self.related_writers[part]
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
                rel_writer.write_public(
                    values,
                    self._public_row(rel_writer, values),
                    sampled=sampled,
                    key=key,
                )
        if collocations:
            if part not in self.related_colloc_writers:
                target = active_target.with_name(
                    self._sidecar_name(
                        part, f"related_collocations{TSV_SUFFIX}"
                    )
                )
                self.related_colloc_writers[part] = open_writer(
                    stack, target, list(RELATED_COLLOCATIONS_COLUMNS)
                )
            col_writer = self.related_colloc_writers[part]
            self.related_colloc_affected[part] = (
                self.related_colloc_affected.get(part, 0) + 1
            )
            self.related_colloc_items[part] = self.related_colloc_items.get(
                part, 0
            ) + len(collocations)
            for col_item in collocations:
                values = col_item.to_cells(record_row)
                col_writer.write_public(
                    values,
                    self._public_row(col_writer, values),
                    sampled=sampled,
                    key=key,
                )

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
                self._sidecar_name(part, f"related_tags_schemas{TSV_SUFFIX}")
            )
            self.related_tags_writers[part] = open_writer(
                stack, target, list(RELATED_TAGS_SCHEMA_COLUMNS)
            )
        writer = self.related_tags_writers[part]
        pair = (item_id, tags_json)
        writer.write_public(
            pair,
            self._public_row(writer, pair),
            sampled=True,
            key=item_id,
        )
        return item_id

    def _clean_pl_forms(
        self, part: str, row: dict[str, str]
    ) -> dict[str, str]:
        """Clean citation tags and split unambiguous form variants."""
        if not self.clean_pl_forms:
            return row
        updated, stats = clean_pl_forms_row(row)
        self.pl_form_stats.setdefault(part, PlFormCleanupStats()).merge(stats)
        return updated

    def _write_pl_etymology(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> None:
        """Split Kaikki PL ``etymology_*`` columns into sparse TSVs."""
        if not self.clean_pl_etymology:
            return
        part, active_target = location
        record_row, row = record
        sampled, key = sampling
        text_cell = row.get("etymology_texts", "")
        if text_cell:
            if part not in self.pl_ety_writers:
                target = active_target.with_name(
                    self._sidecar_name(part, f"etymology{TSV_SUFFIX}")
                )
                self.pl_ety_writers[part] = open_writer(
                    stack, target, list(PL_ETYMOLOGY_COLUMNS)
                )
            writer = self.pl_ety_writers[part]
            self.pl_ety_rows[part] = self.pl_ety_rows.get(part, 0) + 1
            values = (str(record_row), text_cell)
            writer.write_public(
                values,
                self._public_row(writer, values),
                sampled=sampled,
                key=key,
            )
        link_rows = encode_pl_etymology_links(row.get("etymology_links", ""))
        if link_rows:
            if part not in self.pl_ety_link_writers:
                target = active_target.with_name(
                    self._sidecar_name(part, f"etymology_links{TSV_SUFFIX}")
                )
                self.pl_ety_link_writers[part] = open_writer(
                    stack, target, list(PL_ETYMOLOGY_LINK_COLUMNS)
                )
            lwriter = self.pl_ety_link_writers[part]
            self.pl_ety_link_rows[part] = (
                self.pl_ety_link_rows.get(part, 0) + 1
            )
            for display, target_enc in link_rows:
                lvals = (str(record_row), display, target_enc)
                lwriter.write_public(
                    lvals,
                    self._public_row(lwriter, lvals),
                    sampled=sampled,
                    key=key,
                )

    def _compact_sense_index_cell(
        self, row: dict[str, str], part_cols: set[str]
    ) -> None:
        """Compact ``senses.sense_index`` when configured."""
        if (
            self.compact_sense_index
            and self.compact_sense_index.column in part_cols
        ):
            col = self.compact_sense_index.column
            row[col] = compact_sense_index_cell(
                row.get(col, ""), self.compact_sense_index
            )

    def _extract_forms_sense_index(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> None:
        """Validate ``forms.sense_index`` rule and log exceptions."""
        rule = self.forms_sense_index_rule
        part, active_target = location
        if rule is None or not self._part_has_col(part, rule.target_column):
            return
        record_row, row = record
        exc_cell, matched = extract_forms_sense_index_exception(row, rule)
        if matched:
            self.forms_si_matched[part] = (
                self.forms_si_matched.get(part, 0) + 1
            )
            return
        if exc_cell is None:
            return
        if part not in self.forms_si_exc_writers:
            fname = self._sidecar_name(
                part, f"{rule.exceptions_table}{TSV_SUFFIX}"
            )
            target = active_target.with_name(fname)
            self.forms_si_exc_writers[part] = open_writer(
                stack, target, list(FORMS_SENSE_INDEX_EXCEPTION_COLUMNS)
            )
        writer = self.forms_si_exc_writers[part]
        sampled, key = sampling
        values = (str(record_row), exc_cell)
        writer.write_public(
            values,
            self._public_row(writer, values),
            sampled=sampled,
            key=key,
        )

    def _extract_derived_heads(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> None:
        """Validate head templates and record args.2 exceptions."""
        part, active_target = location
        rule = self.derived_head_rules.get(part)
        if rule is None:
            return
        record_row, row = record
        exc_cell, matched = extract_inflected_head_templates(row)
        if matched:
            self.head_matched[part] = self.head_matched.get(part, 0) + 1
            return
        if exc_cell is None:
            msg = "Missing args.2 value for head-template exception"
            raise ValueError(msg)
        exc_cols = [rule.key_column, "head_templates.args.2"]
        if part not in self.head_exc_writers:
            target = active_target.with_name(
                f"{rule.exceptions_table}{TSV_SUFFIX}"
            )
            self.head_exc_writers[part] = open_writer(
                stack, target, expand_column_names(exc_cols, self.split_ids)
            )
        writer = self.head_exc_writers[part]
        sampled, key = sampling
        row_key = (
            str(record_row)
            if rule.key_column in ROW_KEY_COLUMNS
            else row.get(rule.key_column, "")
        )
        exc_row = {
            rule.key_column: row_key,
            "head_templates.args.2": exc_cell,
        }
        values = expand_row_values(exc_cols, exc_row, self.split_ids)
        writer.write_public(
            values,
            self._public_row(writer, values),
            sampled=sampled,
            key=key,
        )

    def _deferred_forms_writer(
        self,
        stack: ExitStack,
        part: str,
        active_target: Path,
        rule: FormDeferralRule,
    ) -> SampledTsvWriter:
        """Return or open the deferred-forms TSV writer for ``part``."""
        if part not in self.deferred_forms:
            fname = self._sidecar_name(part, f"{rule.table_name}{TSV_SUFFIX}")
            deferred_target = (
                self.root
                / DEFERRED_DIRNAME
                / active_target.relative_to(self.root).with_name(fname)
            )
            self.deferred_forms[part] = open_writer(
                stack, deferred_target, list(DEFERRED_FORM_COLUMNS)
            )
        return self.deferred_forms[part]

    def _write_deferred_forms(
        self,
        writer: SampledTsvWriter,
        part: str,
        record: tuple[int, dict[str, str], tuple[DeferredFormRow, ...]],
        sampling: tuple[bool, str],
    ) -> None:
        """Stream malformed form elements to the deferred-forms TSV."""
        record_row, row, items = record
        sampled, key = sampling
        reasons = self.deferred_forms_reasons.setdefault(part, {})
        self.deferred_forms_rows[part] = (
            self.deferred_forms_rows.get(part, 0) + 1
        )
        for item in items:
            values = item.to_cells(record_row, row)
            writer.write_public(
                values,
                self._public_row(writer, values),
                sampled=sampled,
                key=key,
            )
            reasons[item.reason] = reasons.get(item.reason, 0) + 1

    def _extract_form_headers(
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
            self._write_form_headers(
                stack,
                (part, active_target),
                (record_row, exceptions),
                sampling,
                rule,
            )
        return updated

    def _write_form_headers(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[int, tuple[FormHeaderRow, ...]],
        sampling: tuple[bool, str],
        rule: FormHeaderRule,
    ) -> None:
        """Stream non-standard headers to ``form_table_headers``."""
        part, active_target = location
        record_row, items = payload
        sampled, key = sampling
        if part not in self.form_headers:
            fname = self._sidecar_name(part, f"{rule.table_name}{TSV_SUFFIX}")
            target = active_target.with_name(fname)
            self.form_headers[part] = open_writer(
                stack, target, list(FORM_HEADER_COLUMNS)
            )
        writer = self.form_headers[part]
        self.form_headers_rows[part] = self.form_headers_rows.get(part, 0) + 1
        for item in items:
            values = item.to_cells(record_row)
            writer.write_public(
                values,
                self._public_row(writer, values),
                sampled=sampled,
                key=key,
            )

    def _public_row(
        self, writer: SampledTsvWriter, values: tuple[str, ...]
    ) -> list[str] | None:
        """Return the sample row matching ``writer.sample_columns``."""
        if not self.public:
            return None
        if len(writer.sample_columns) > len(values):
            return [*values, self.source]
        return list(values)

    def _plwn_summary(
        self, summary: dict[str, Any], part: str, part_cols_set: set[str]
    ) -> dict[str, Any]:
        """Build simplified summary for normalized plWordNet tables."""
        summary["columns"] = self._plwn_columns()
        summary["json_columns"] = []
        self._apply_column_metadata(summary, part, part_cols_set)
        if part in self.deferred:
            summary["deferred_file"] = deferred_summary(
                self.root,
                self.deferred[part],
                (self.columns, self.json_columns),
                self.deferred_by_reason[part],
                self.deferred_by_cols[part],
            )
        return summary

    def _finish_active_summary(
        self,
        summary: dict[str, Any],
        part: str,
        part_cols_set: set[str],
    ) -> dict[str, Any]:
        """Attach sidecar summaries to an active table summary."""
        if part in self.deferred:
            summary["deferred_file"] = deferred_summary(
                self.root,
                self.deferred[part],
                (self.columns, self.json_columns),
                self.deferred_by_reason[part],
                self.deferred_by_cols[part],
            )
        if part in self.deferred_forms:
            summary[DEFERRED_FORMS_KEY] = deferred_forms_summary(
                self.root,
                self.deferred_forms[part],
                self.deferred_forms_reasons[part],
                self.deferred_forms_rows[part],
            )
        if part in self.etymology_nodes:
            summary[ETYMOLOGY_NODES_KEY] = etymology_nodes_summary(
                self.root,
                self.etymology_nodes[part],
                self.etymology_nodes_rows[part],
                drop_template_index=not self.etymology_nodes_multi_tmpl.get(
                    part, False
                ),
            )
        self._apply_etymology_links_metadata(summary, part)
        self._apply_related_metadata(summary, part)
        self._apply_pl_etymology_metadata(summary, part)
        if self.form_header_rule and (
            part in self.form_headers
            or self.form_headers_standard.get(part, 0) > 0
        ):
            summary[FORM_HEADERS_KEY] = form_headers_summary(
                self.root,
                self.form_headers.get(part),
                self.form_header_rule,
                (
                    self.form_headers_rows.get(part, 0),
                    self.form_headers_standard.get(part, 0),
                ),
            )
        self._apply_derived_row_metadata(summary, part)
        _ = part_cols_set
        return summary

    def active_summary(
        self, part: str, base_lifted: dict[str, Any]
    ) -> dict[str, Any]:
        """Return the summary dictionary of one active table."""
        part_cols = self._columns_for(part)
        part_cols_set = set(part_cols)
        omitted = self._omitted_for(part)
        part_consts = self._constants_for(part)
        raw_objs = filter_unwrapped_objects(self.unwrapped_objs, omitted)
        dead_objs = tuple(
            name
            for name, keys in raw_objs.items()
            if not keys
            and not any(
                col.startswith(f"{name.rpartition(SEPARATOR)[0]}{SEPARATOR}")
                for col in (*part_cols, *part_consts)
            )
        )
        lifted_meta = filter_sparse_metadata(
            base_lifted, (*omitted, *dead_objs)
        )
        part_dict_cols = tuple(
            spec.column
            for spec in self._dict_specs_for(part)
            if not spec.element_wise
            and self._dict_key(part, spec) in self.dict_writers
        )
        companion_cols = tuple(
            col for _, cols in self._companions_for(part) for col in cols
        )
        companion_cols_set = set(companion_cols)
        part_derived_head = self._derived_head_cols_for(part)
        part_derived_set = set(part_derived_head)
        part_derived_src = (
            (self.forms_source_rule.source_column,)
            if self.forms_source_rule
            and self._part_has_col(part, self.forms_source_rule.source_column)
            else ()
        )
        part_derived_si = (
            (self.forms_sense_index_rule.target_column,)
            if self.forms_sense_index_rule
            and self._part_has_col(
                part, self.forms_sense_index_rule.target_column
            )
            else ()
        )
        part_compact_si = (
            (self.compact_sense_index.column,)
            if self.compact_sense_index
            and self.compact_sense_index.column in part_cols_set
            else ()
        )
        part_extracted_links = (
            ("etymology_links",)
            if self.clean_etymology
            and self._part_has_col(part, "etymology_links")
            else ()
        )
        active_json = drop_columns(
            expand_labelled_columns(
                expand_columns(self.json_columns, self.unwrapped_objs),
                self.unwrapped_labelled,
            ),
            (
                *omitted,
                *part_consts,
                *self.mapped,
                *self.derived_prefixes,
                *self.compact_bools,
                *self.unquoted_json,
                *self.shape_constants,
                *companion_cols,
                *part_derived_head,
                *part_derived_src,
                *part_derived_si,
                *part_compact_si,
                *part_extracted_links,
                *(RELATED_SOURCE_COLUMNS if self.clean_related else ()),
                *(
                    ("etymology_texts", "etymology_links")
                    if self.clean_pl_etymology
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
            self.unwrapped_labelled, omitted
        )
        labelled_triples = {
            lifted_part(prefix, key)
            for prefix in active_unwrapped_labelled
            for key in ("label", "text", "html")
        }
        part_unwrapped = [
            col
            for col in self.unwrapped
            if col in part_cols_set
            or col in part_consts
            or col in companion_cols_set
            or col in part_derived_set
            or col in active_unwrapped_objs
            or col in labelled_triples
            or (self.clean_pl_etymology and col == "etymology_texts")
        ]
        summary = self.active[part].summary(self.root)
        if self.plwn_writer is not None:
            return self._plwn_summary(summary, part, part_cols_set)
        summary["columns"] = expand_column_names(part_cols, self.split_ids)
        summary["json_columns"] = expand_column_names(
            active_json, self.split_ids
        )
        if part_split_ids := split_id_metadata(part_cols, self.split_ids):
            summary[SPLIT_ID_COLUMNS_KEY] = part_split_ids
        if part_unwrapped:
            summary[UNWRAPPED_LISTS_KEY] = part_unwrapped
        part_depths = {
            col: depth
            for col, depth in self.unwrapped_depths.items()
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
        self._apply_column_metadata(summary, part, part_cols_set)
        summary.update(lifted_meta)
        return self._finish_active_summary(summary, part, part_cols_set)

    def _apply_derived_row_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach forms.source, forms.sense_index and head metadata."""
        self._apply_forms_source_metadata(summary, part)
        self._apply_forms_sense_index_metadata(summary, part)
        self._apply_head_metadata(summary, part)

    def _apply_pl_etymology_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach Kaikki PL form cleanup and etymology metadata."""
        if stats := self.pl_form_stats.get(part):
            summary[PL_FORMS_CLEANUP_KEY] = stats.to_summary()
        if not self.clean_pl_etymology:
            return
        entry: dict[str, Any] = {
            "equal_target_marker": PL_ETYMOLOGY_LINK_EQUAL_MARKER,
            "default_target_suffix": PL_ETYMOLOGY_LINK_DEFAULT_SUFFIX,
        }
        if t_writer := self.pl_ety_writers.get(part):
            t_entry = t_writer.summary(self.root)
            t_entry["columns"] = list(PL_ETYMOLOGY_COLUMNS)
            t_entry["json_columns"] = list(PL_ETYMOLOGY_JSON_COLUMNS)
            t_entry["affected_rows"] = self.pl_ety_rows.get(part, 0)
            entry["texts_file"] = t_entry
        if l_writer := self.pl_ety_link_writers.get(part):
            l_entry = l_writer.summary(self.root)
            l_entry["columns"] = list(PL_ETYMOLOGY_LINK_COLUMNS)
            l_entry["json_columns"] = list(PL_ETYMOLOGY_LINK_JSON_COLUMNS)
            l_entry["affected_rows"] = self.pl_ety_link_rows.get(part, 0)
            entry["links_file"] = l_entry
        summary[PL_ETYMOLOGY_KEY] = entry

    def _apply_related_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach normalized ``related.tsv`` summary metadata."""
        if not self.clean_related:
            return
        entry: dict[str, Any] = {
            "equal_sense_marker": RELATED_EQUAL_SENSE_MARKER,
        }
        if writer := self.related_writers.get(part):
            entry.update(writer.summary(self.root))
            entry["columns"] = list(RELATED_COLUMNS)
            entry["json_columns"] = list(RELATED_JSON_COLUMNS)
            entry["affected_rows"] = self.related_rows_count.get(part, 0)
        if tags_writer := self.related_tags_writers.get(part):
            tags_entry = tags_writer.summary(self.root)
            tags_entry["columns"] = list(RELATED_TAGS_SCHEMA_COLUMNS)
            tags_entry["json_columns"] = list(RELATED_TAGS_SCHEMA_JSON_COLUMNS)
            entry["tags_schemas_file"] = tags_entry
        if colloc_writer := self.related_colloc_writers.get(part):
            colloc_entry = colloc_writer.summary(self.root)
            colloc_entry["columns"] = list(RELATED_COLLOCATIONS_COLUMNS)
            colloc_entry["json_columns"] = list(
                RELATED_COLLOCATIONS_JSON_COLUMNS
            )
            colloc_entry["affected_rows"] = self.related_colloc_affected.get(
                part, 0
            )
            colloc_entry["items"] = self.related_colloc_items.get(part, 0)
            entry["collocations_file"] = colloc_entry
        if notes := self.related_notes.get(part):
            entry["kept_notes"] = {
                "zob_prefix": notes.zob_prefix,
                "por_prefix": notes.por_prefix,
                "self_references": notes.self_references,
            }
        summary[RELATED_KEY] = entry

    def _apply_etymology_links_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach ``etymology_links.tsv`` summary metadata."""
        if part in self.etymology_links:
            summary[ETYMOLOGY_LINKS_KEY] = etymology_links_summary(
                self.root,
                self.etymology_links[part],
                self.etymology_links_rows[part],
            )

    def finalize_etymology_nodes(self) -> None:
        """Strip constant ``template_index`` after writers close."""
        for part, node_path in self.etymology_nodes_paths.items():
            if not self.etymology_nodes_multi_tmpl.get(part, False):
                strip_tsv_column(node_path, "template_index")
                strip_tsv_column(
                    node_path.with_name(f"sample_{node_path.name}"),
                    "template_index",
                )

    def _apply_forms_source_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach ``forms.source`` derivation metadata."""
        if not (
            self.forms_source_rule
            and self._part_has_col(part, self.forms_source_rule.source_column)
        ):
            return
        exc_entry: dict[str, Any] | None = None
        if exc_writer := self.forms_source_exc_writers.get(part):
            exc_entry = exc_writer.summary(self.root)
            exc_entry["columns"] = list(FORMS_SOURCE_EXCEPTION_COLUMNS)
            exc_entry["json_columns"] = [self.forms_source_rule.source_column]
        summary[DERIVED_FORMS_SOURCE_KEY] = derived_forms_source_summary(
            self.forms_source_rule,
            self.forms_source_matched.get(part, 0),
            exc_entry,
        )

    def _apply_forms_sense_index_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach ``forms.sense_index`` derivation metadata."""
        rule = self.forms_sense_index_rule
        if not (rule and self._part_has_col(part, rule.target_column)):
            return
        exc_entry: dict[str, Any] | None = None
        if exc_writer := self.forms_si_exc_writers.get(part):
            exc_entry = exc_writer.summary(self.root)
            exc_entry["columns"] = list(FORMS_SENSE_INDEX_EXCEPTION_COLUMNS)
            exc_entry["json_columns"] = [rule.target_column]
        summary[DERIVED_FORMS_SENSE_INDEX_KEY] = (
            derived_forms_sense_index_summary(
                rule,
                self.forms_si_matched.get(part, 0),
                exc_entry,
            )
        )

    def _apply_head_metadata(self, summary: dict[str, Any], part: str) -> None:
        """Attach head-template reconstruction metadata."""
        rule = self.derived_head_rules.get(part)
        if rule is None:
            return
        exc_entry: dict[str, Any] | None = None
        if exc_writer := self.head_exc_writers.get(part):
            exc_entry = exc_writer.summary(self.root)
            exc_cols = [rule.key_column, "head_templates.args.2"]
            exc_json = [c for c in exc_cols if c not in ROW_KEY_COLUMNS]
            exc_entry["columns"] = expand_column_names(
                exc_cols, self.split_ids
            )
            exc_entry["json_columns"] = expand_column_names(
                exc_json, self.split_ids
            )
            if exc_split := split_id_metadata(exc_cols, self.split_ids):
                exc_entry[SPLIT_ID_COLUMNS_KEY] = exc_split
        summary[DERIVED_HEAD_TEMPLATES_KEY] = derived_head_summary(
            rule,
            self.head_matched.get(part, 0),
            exc_entry,
        )

    def _apply_column_metadata(
        self,
        summary: dict[str, Any],
        part: str,
        part_cols_set: set[str],
    ) -> None:
        """Attach column-level filtering and collapse metadata."""
        if self.sparse and part not in self.splits:
            summary[SPARSE_COLUMNS_KEY] = list(self.sparse)
        part_comp_cols = {
            col for _, cols in self._companions_for(part) for col in cols
        }
        part_all_cols = part_cols_set | part_comp_cols
        part_required = [c for c in self.required if c in part_all_cols]
        if part_required:
            summary[REQUIRED_COLUMNS_KEY] = part_required
        if part_consts := self._constants_for(part):
            summary[CONSTANT_COLUMNS_KEY] = part_consts
        self._apply_derived_metadata(summary, part, part_cols_set)

    def _apply_derived_metadata(
        self,
        summary: dict[str, Any],
        part: str,
        part_cols_set: set[str],
    ) -> None:
        """Attach mapped, shape, dedup, uniform and dictionary meta."""
        if dup_count := self.dropped_dup_rows.get(part, 0):
            summary[DEDUPLICATED_ROWS_KEY] = dup_count
        part_mapped = {
            target: {
                "source": src,
                "mapping": dict(
                    sorted(self.mapped_values.get((part, target), {}).items())
                ),
            }
            for target, src in self.mapped.items()
            if (part, target) in self.mapped_values
        }
        if part_mapped:
            summary[MAPPED_COLUMNS_KEY] = part_mapped
        if self.derived_prefixes:
            summary[DERIVED_PREFIX_COLUMNS_KEY] = {
                target: {"source": spec.source, "separator": spec.separator}
                for target, spec in self.derived_prefixes.items()
            }
        if self.derived_templates:
            summary[DERIVED_TEMPLATE_COLUMNS_KEY] = {
                target: {"source": spec.source, "prefix": spec.prefix}
                for target, spec in self.derived_templates.items()
            }
        part_compact_bools = [
            c for c in self.compact_bools if c in part_cols_set
        ]
        if part_compact_bools:
            summary[COMPACT_BOOL_COLUMNS_KEY] = part_compact_bools
        part_unquoted = [c for c in self.unquoted_json if c in part_cols_set]
        if part_unquoted:
            summary[UNQUOTED_JSON_COLUMNS_KEY] = part_unquoted
        if self.shape_constants:
            summary[SHAPE_CONSTANT_COLUMNS_KEY] = {
                col: {
                    "template": spec.template_column,
                    "value": spec.leaf_value,
                }
                for col, spec in self.shape_constants.items()
            }
        part_comp_cols = {
            col for _, cols in self._companions_for(part) for col in cols
        }
        part_all_cols = part_cols_set | part_comp_cols
        part_filtered = {
            col: sorted(vals)
            for col, vals in self.filtered_values.items()
            if col in part_all_cols
        }
        if part_filtered:
            summary[FILTERED_VALUES_KEY] = part_filtered
        part_patterns = {
            col: [pat.pattern for pat in pats]
            for col, pats in self.filtered_patterns.items()
            if col in part_all_cols
        }
        if part_patterns:
            summary[FILTERED_VALUE_PATTERNS_KEY] = part_patterns
        self._apply_collection_metadata(summary, part, part_cols_set)

    def _apply_empty_and_compact_metadata(
        self, summary: dict[str, Any], part: str, part_cols_set: set[str]
    ) -> None:
        """Attach empty-cell, text-cleanup, and sense_index metadata."""
        part_empty_null = [
            c
            for c in EMPTY_NULL_COLUMNS.get(self.source, ())
            if c in part_cols_set
        ]
        if part_empty_null:
            summary[EMPTY_NULL_COLUMNS_KEY] = part_empty_null
        part_empty_list = [
            c
            for c in EMPTY_LIST_COLUMNS.get(self.source, ())
            if c in part_cols_set
        ]
        if part_empty_list:
            summary[EMPTY_LIST_COLUMNS_KEY] = part_empty_list
        if self.text_cleanup is not None:
            self.text_cleanup_stats.get(
                part, TextCleanupStats()
            ).apply_summary(summary, self.text_cleanup, part_cols_set)
        if (
            self.compact_sense_index
            and self.compact_sense_index.column in part_cols_set
        ):
            summary[COMPACT_SENSE_INDEX_KEY] = {
                "column": self.compact_sense_index.column,
                "default": self.compact_sense_index.default,
                "suffix": self.compact_sense_index.suffix,
            }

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
        self._apply_empty_and_compact_metadata(summary, part, part_cols_set)
        part_tmpl_filt = {
            rule.group: {
                "excluded_names": sorted(rule.excluded_names),
                "affected_rows": self.tmpl_filtered_affected.get(
                    (part, rule.group), 0
                ),
                "removed_items": self.tmpl_filtered_removed.get(
                    (part, rule.group), 0
                ),
            }
            for rule in self.template_filters
            if set(rule.columns) <= part_cols_set
        }
        if part_tmpl_filt:
            summary[FILTERED_TEMPLATES_KEY] = part_tmpl_filt
        part_comp_cols = {
            col for _, cols in self._companions_for(part) for col in cols
        }
        part_all_cols = part_cols_set | part_comp_cols
        if self.clean_etymology and "etymology_links" in self.active_columns:
            part_all_cols.add("etymology_links")
        if self.forms_sense_index_rule and self._part_has_col(
            part, self.forms_sense_index_rule.target_column
        ):
            part_all_cols.add(self.forms_sense_index_rule.target_column)
        if self.clean_related:
            part_all_cols.update(RELATED_SOURCE_COLUMNS)
        if self.clean_pl_etymology:
            part_all_cols.add("etymology_links")
        part_dedup = {
            group: {
                "columns": list(cols),
                "affected_rows": self.dedup_affected.get((part, group), 0),
                "removed_items": self.dedup_removed.get((part, group), 0),
            }
            for group, cols in self.dedup_groups.items()
            if set(cols) <= part_all_cols
        }
        if part_dedup:
            summary[DEDUPLICATED_LISTS_KEY] = part_dedup
        part_dicts = {
            spec.column: dictionary_summary(
                self.root,
                self.dict_writers[self._dict_key(part, spec)],
                spec,
            )
            for spec in self._dict_specs_for(part)
            if self._dict_key(part, spec) in self.dict_writers
        }
        if part_dicts:
            summary[DICTIONARY_COLUMNS_KEY] = part_dicts
        part_companions = {
            spec.table_name: companion_summary(
                self.root,
                self.companion_writers.get((part, spec.table_name)),
                spec,
                val_cols,
                self.split_ids,
            )
            for spec, val_cols in self._companions_for(part)
            if (part, spec.table_name) in self.companion_writers
            or spec.always_record
        }
        if part_companions:
            summary[COMPANION_TABLES_KEY] = part_companions


def _make_plwn_writer(
    location: tuple[Path, Path],
    identity: tuple[str, str],
    active_columns: list[str],
    *,
    options: tuple[bool, dict[str, str] | None],
) -> PlWordNetSynsetWriter | PlWordNetEntryWriter | None:
    """Create a plWordNet synset or entry writer when applicable."""
    root, directory = location
    source, table = identity
    public, plwn_rel_types = options
    if source != PLWN_SOURCE:
        return None
    rel_map = plwn_rel_types if plwn_rel_types is not None else {}
    col_set = set(active_columns)
    if table == "synsets" and col_set >= PLWN_SYNSET_SOURCE_COLUMNS:
        return PlWordNetSynsetWriter(
            root=root, directory=directory, rel_types=rel_map, public=public
        )
    if table == "lexical_entries" and col_set >= PLWN_ENTRY_SOURCE_COLUMNS:
        return PlWordNetEntryWriter(
            root=root, directory=directory, rel_types=rel_map, public=public
        )
    return None


def _attach_plwn_relation_types(
    root: Path,
    source: str,
    tables: dict[str, dict[str, dict[str, Any]]],
    rel_types: dict[str, str] | None,
    *,
    public: bool,
) -> None:
    """Write shared plWordNet ``relation_types.tsv`` and link it."""
    if not rel_types:
        return
    rt_meta = write_plwn_relation_types(
        root, root / source, rel_types, public=public
    )
    if rt_meta is None:
        return
    for file_tables in tables.values():
        for tbl_meta in file_tables.values():
            for key in (PLWN_SYNSETS_KEY, PLWN_ENTRIES_KEY):
                if key in tbl_meta:
                    tbl_meta[key]["relation_types_file"] = rt_meta


def export_table(
    root: Path,
    raw: RawSource,
    table: str,
    files: list[str],
    *,
    options: tuple[bool, dict[str, str] | None] = (False, None),
) -> dict[str, dict[str, Any]]:
    """Copy the ``table`` of ``files`` to TSVs and summarize them.

    The result has the table, or a table for each value of its
    partition column, in the order of their first rows.
    """
    public, plwn_rel_types = options
    source = raw.source
    first = raw.files[files[0]][table]
    reshaped = RESHAPED.get(source)
    if reshaped is None:
        columns, json_list, partition = (
            list(first["columns"]),
            list(first["json_columns"]),
            None,
        )
    else:
        columns, json_list, partition = (
            reshaped.export_columns(first),
            reshaped.json_columns(first),
            reshaped.partition,
        )
    unwrapped = singleton_columns_for(source, columns)
    unwrapped_depths = singleton_depths_for(source, unwrapped)
    unwrapped_objs = unwrapped_objects_for(source, unwrapped)
    unwrapped_labelled = unwrapped_labelled_for(source, unwrapped)
    expanded_columns = expand_labelled_columns(
        expand_columns(columns, unwrapped_objs), unwrapped_labelled
    )
    sparse = sparse_columns_for(source, expanded_columns)
    remaining = drop_columns(expanded_columns, sparse)
    constants = constant_columns_for(source, remaining)
    after_const = drop_columns(remaining, tuple(constants))
    mapped = mapped_columns_for(source, after_const)
    derived_prefixes = {
        target: spec
        for target, spec in DERIVED_PREFIX_COLUMNS.get(source, {}).items()
        if target in after_const and spec.source in after_const
    }
    derived_templates = (
        {
            target: spec
            for target, spec in DERIVED_TEMPLATE_COLUMNS.get(
                source, {}
            ).items()
            if target in after_const and spec.source in after_const
        }
        if table == "lexical_entries"
        else {}
    )
    shape_constants = shape_constant_columns_for(source, after_const)
    kept_columns = drop_columns(
        after_const,
        (*mapped, *derived_prefixes, *derived_templates, *shape_constants),
    )
    companions = companion_tables_for(source, kept_columns)
    main_companion_cols = tuple(
        col for spec, cols in companions if not spec.table_part for col in cols
    )
    active_columns = drop_columns(kept_columns, main_companion_cols)
    required = required_columns_for(source, kept_columns)
    self_form_of = self_form_of_check_for(source, kept_columns)
    filtered_values = filtered_values_for(source, kept_columns)
    filtered_patterns = filtered_value_patterns_for(source, kept_columns)
    uniform_lists = uniform_list_columns_for(source, active_columns)
    form_deferral = form_deferral_rule_for(source, active_columns)
    form_header_rule = form_header_rule_for(source, active_columns)
    forms_source_rule = forms_source_rule_for(source, active_columns)
    derived_head_rules = derived_head_rules_for(source, active_columns)
    template_filters = template_filters_for(source, active_columns)
    dedup_groups = deduplicated_lists_for(source, kept_columns)
    dictionary_specs = dictionary_columns_for(source, active_columns)
    split_ids = split_id_columns_for(source, active_columns, mapped=mapped)
    splits = {
        s.table_name: s for s in table_splits_for(source, active_columns)
    }
    name = Path(first["path"]).with_suffix(TSV_SUFFIX)
    path = root / (Path(source) / name.name if len(files) > 1 else name)
    plwn_writer = _make_plwn_writer(
        (root, path.parent),
        (source, table),
        active_columns,
        options=options,
    )
    writers = TableWriters(
        root=root,
        source=source,
        columns=columns,
        active_columns=active_columns,
        json_columns=json_list,
        unwrapped=unwrapped,
        unwrapped_depths=unwrapped_depths,
        unwrapped_objs=unwrapped_objs,
        unwrapped_labelled=unwrapped_labelled,
        sparse=sparse,
        required=required,
        self_form_of=self_form_of,
        constants=constants,
        mapped=mapped,
        derived_prefixes=derived_prefixes,
        derived_templates=derived_templates,
        compact_bools=tuple(
            c
            for c in COMPACT_BOOL_COLUMNS.get(source, ())
            if c in kept_columns
        ),
        unquoted_json=tuple(
            c
            for c in UNQUOTED_JSON_COLUMNS.get(source, ())
            if c in kept_columns
        ),
        shape_constants=shape_constants,
        filtered_values={k: frozenset(v) for k, v in filtered_values.items()},
        filtered_patterns={
            k: tuple(re.compile(p) for p in pats)
            for k, pats in filtered_patterns.items()
        },
        uniform_lists=uniform_lists,
        form_deferral=form_deferral,
        form_header_rule=form_header_rule,
        forms_source_rule=forms_source_rule,
        forms_sense_index_rule=forms_sense_index_rule_for(
            source, active_columns
        ),
        compact_sense_index=(
            s
            if (s := COMPACT_SENSE_INDEX.get(source))
            and s.column in active_columns
            else None
        ),
        derived_head_rules=derived_head_rules,
        template_filters=template_filters,
        clean_etymology=source in ETYMOLOGY_CLEANUP_SOURCES,
        clean_related=(
            source in RELATED_CLEANUP_SOURCES
            and set(RELATED_SOURCE_COLUMNS) <= set(active_columns)
        ),
        clean_pl_forms=(
            source in PL_CLEANUP_SOURCES and "forms.form" in active_columns
        ),
        clean_pl_etymology=(
            source in PL_CLEANUP_SOURCES
            and {"etymology_texts", "etymology_links"} <= set(active_columns)
        ),
        plwn_writer=plwn_writer,
        text_cleanup=TEXT_CLEANUP_SPECS.get(source),
        dedup_groups=dedup_groups,
        deduplicate_rows=source in DEDUPLICATE_ROWS,
        companions=companions,
        dictionary_specs=dictionary_specs,
        split_ids=split_ids,
        splits=splits,
        public=public,
        active={},
        deferred={},
        deferred_by_reason={},
        deferred_by_cols={},
        deferred_forms={},
        deferred_forms_reasons={},
        deferred_forms_rows={},
        form_headers={},
        form_headers_rows={},
        form_headers_standard={},
        forms_source_exc_writers={},
        forms_source_matched={},
        forms_si_exc_writers={},
        forms_si_matched={},
        head_exc_writers={},
        head_matched={},
        dedup_removed={},
        dedup_affected={},
        tmpl_filtered_removed={},
        tmpl_filtered_affected={},
        etymology_nodes={},
        etymology_nodes_rows={},
        etymology_nodes_paths={},
        etymology_nodes_multi_tmpl={},
        etymology_links={},
        etymology_links_rows={},
        related_writers={},
        related_rows_count={},
        related_tags_writers={},
        related_tags_ids={},
        related_colloc_writers={},
        related_colloc_affected={},
        related_colloc_items={},
        related_notes={},
        pl_form_stats={},
        pl_ety_writers={},
        pl_ety_rows={},
        pl_ety_link_writers={},
        pl_ety_link_rows={},
        text_cleanup_stats={},
        seen_rows={},
        dropped_dup_rows={},
        companion_writers={},
        dict_writers={},
        dict_ids={},
        mapped_values={},
    )
    with ExitStack() as stack:
        for key, row in table_rows(raw, table, files, reshaped):
            part = partition_name(row[partition]) if partition else table
            target = (
                path.with_name(f"{part}{TSV_SUFFIX}") if partition else path
            )
            writers.write(stack, part, target, row, key)
    writers.finalize_etymology_nodes()
    base_lifted = reshaped.describe(first) if reshaped else {}
    return _collect_table_summaries(
        writers,
        base_lifted,
        (root, path.parent),
        (plwn_writer, plwn_rel_types),
        public=public,
    )


def _collect_table_summaries(
    writers: TableWriters,
    base_lifted: dict[str, Any],
    location: tuple[Path, Path],
    plwn: tuple[
        PlWordNetSynsetWriter | PlWordNetEntryWriter | None,
        dict[str, str] | None,
    ],
    *,
    public: bool,
) -> dict[str, dict[str, Any]]:
    """Build per-part summary dicts after table export finishes."""
    root, directory = location
    plwn_writer, plwn_rel_types = plwn
    out: dict[str, dict[str, Any]] = {}
    for part in writers.active:
        summary = writers.active_summary(part, base_lifted)
        if plwn_writer is not None:
            rt_meta = (
                write_plwn_relation_types(
                    root, directory, plwn_writer.rel_types, public=public
                )
                if plwn_rel_types is None
                else None
            )
            key = (
                PLWN_SYNSETS_KEY
                if isinstance(plwn_writer, PlWordNetSynsetWriter)
                else PLWN_ENTRIES_KEY
            )
            summary[key] = plwn_writer.summary(rt_meta)
        out[part] = summary
    return out


def export_source(
    root: Path, public: frozenset[str], raw: RawSource
) -> tuple[str, dict[str, dict[str, dict[str, Any]]], int, int]:
    """Copy every table of one source and return its summary."""
    shutil.rmtree(root / raw.source, ignore_errors=True)
    shutil.rmtree(root / DEFERRED_DIRNAME / raw.source, ignore_errors=True)
    tables: dict[str, dict[str, dict[str, Any]]] = {}
    rows = 0
    deferred = 0
    files = raw.ordered_files()
    if raw.mergeable():
        groups = {raw.source: files}
    else:
        groups = {file: [file] for file in files}
    is_public = raw.source in public
    plwn_rel_types: dict[str, str] | None = (
        {} if raw.source == PLWN_SOURCE else None
    )
    for key, members in groups.items():
        for table in raw.files[members[0]]:
            summaries = export_table(
                root,
                raw,
                table,
                members,
                options=(is_public, plwn_rel_types),
            )
            for name, summary in summaries.items():
                tables.setdefault(key, {})[name] = summary
                rows += int(summary["rows"])
                if "deferred_file" in summary:
                    deferred += int(summary["deferred_file"]["rows"])
    _attach_plwn_relation_types(
        root, raw.source, tables, plwn_rel_types, public=is_public
    )
    return raw.source, tables, rows, deferred


@atomic_stage(SourceWordsOptions, preserve=lambda opts: bool(opts.sources))
def export_source_words(
    options: SourceWordsOptions | None = None,
) -> SourceWordsResult:
    """Copy the completed Stage 00a tables as tab-separated tables."""
    t0 = time.perf_counter()
    opts = options if options is not None else SourceWordsOptions()
    raw_summary = load_yaml(
        (opts.raw_dir / SUMMARY_FILENAME).read_text(encoding="utf-8")
    )
    selected = tuple(dict.fromkeys(opts.sources)) or tuple(
        sorted(raw_summary["tables"])
    )
    require_supported(selected)
    opts.output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = opts.output_dir / SUMMARY_FILENAME
    summary: dict[str, Any] = (
        load_yaml(summary_path.read_text(encoding="utf-8"))
        if summary_path.is_file()
        else {
            "stage": SOURCE_WORDS_DIRNAME,
            "description": "Stage 00a tables as tab-separated tables.",
            "tables": {},
            "stats": {
                "per_source": {},
                "total_records": 0,
                "deferred_per_source": {},
                "total_deferred": 0,
            },
        }
    )
    summary.pop("pipeline_sources", None)
    summary["stats"].setdefault("deferred_per_source", {})
    if not opts.sources:
        summary["tables"] = {}
        summary["stats"]["per_source"] = {}
        summary["stats"]["deferred_per_source"] = {}
    public = public_source_ids(opts.sources_dir)
    inputs = [
        RawSource(opts.raw_dir, source, raw_summary["tables"][source])
        for source in selected
    ]
    for source, tables, count, deferred_count in parallel_map(
        partial(export_source, opts.output_dir, public),
        inputs,
        min(len(inputs), worker_count(opts.workers)),
    ):
        summary["tables"][source] = tables
        summary["stats"]["per_source"][source] = count
        if deferred_count:
            summary["stats"]["deferred_per_source"][source] = deferred_count
        else:
            summary["stats"]["deferred_per_source"].pop(source, None)
        summary["stats"]["total_records"] = sum(
            summary["stats"]["per_source"].values()
        )
        summary["stats"]["total_deferred"] = sum(
            summary["stats"]["deferred_per_source"].values()
        )
        summary["tables"] = dict(sorted(summary["tables"].items()))
        summary["stats"]["per_source"] = dict(
            sorted(summary["stats"]["per_source"].items())
        )
        summary["stats"]["deferred_per_source"] = dict(
            sorted(summary["stats"]["deferred_per_source"].items())
        )
    write_summary_yaml(summary_path, summary, public_keys=("stats",))
    return SourceWordsResult(
        summary_path,
        len(selected),
        sum(summary["stats"]["per_source"][source] for source in selected),
        round(time.perf_counter() - t0, 2),
        deferred=sum(
            summary["stats"]["deferred_per_source"].get(source, 0)
            for source in selected
        ),
    )
