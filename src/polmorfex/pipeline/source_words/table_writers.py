"""Writers and summary helpers of the ``source_words`` stage."""

import json
from dataclasses import dataclass, field
from hashlib import blake2b
from typing import TYPE_CHECKING, Any

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.io import (
    SampledTsvWriter,
    escape,
    json_text,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.pipeline.ccpl_cleanup import (
    CCPL_SOURCE,
    CcplTokenContext,
    ccpl_deferral_hit,
)
from polmorfex.pipeline.conditional_defaults import (
    CONDITIONAL_DEFAULTS_KEY,
    ConditionalDefault,
    encode_defaults,
)
from polmorfex.pipeline.constants import TOKEN_ROWS_SUMMARY_KEY, TSV_SUFFIX
from polmorfex.pipeline.derived_rows import (
    DERIVED_ROWS_KEY,
    EXCEPTIONS_COLUMNS,
    EXCEPTIONS_FILE_KEY,
    EXCEPTIONS_TABLE,
    KeptRow,
    RowFolder,
)
from polmorfex.pipeline.etymology_cleanup import (
    DEFERRED_LINK_COLUMNS,
    DEFERRED_LINK_JSON_COLUMNS,
    DEFERRED_LINKS_KEY,
    ETYMOLOGY_LINK_COLUMNS,
    ETYMOLOGY_LINK_JSON_COLUMNS,
    ETYMOLOGY_LINKS_KEY,
    ETYMOLOGY_NODE_COLUMNS,
    ETYMOLOGY_NODE_DEFAULTS,
    ETYMOLOGY_NODE_JSON_COLUMNS,
    ETYMOLOGY_NODE_MODIFIER_REASON,
    ETYMOLOGY_NODES_KEY,
    LINK_WITHOUT_LANGUAGE_REASON,
    UNPARSABLE_ETYMOLOGY_REASON,
    EtymologyLinkRow,
    EtymologyNode,
    clean_etymology_row,
    deferred_etymology_modifier_columns,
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
    deduplicate_row_lists,
    deduplicate_slot_tags,
    derived_forms_sense_index_summary,
    derived_forms_source_summary,
    extract_forms_sense_index_exception,
    extract_forms_source_exception,
    filter_template_group,
    split_deferred_forms,
    strip_implicit_tag,
)
from polmorfex.pipeline.form_headers import (
    FORM_HEADER_COLUMNS,
    FORM_HEADER_JSON_COLUMNS,
    FORM_HEADERS_KEY,
    FormHeaderRow,
    FormHeaderRule,
    default_rule_summary,
    extract_form_headers,
)
from polmorfex.pipeline.inflected_cleanup import (
    DERIVED_HEAD_TEMPLATES_KEY,
    LEMMA_HEAD_COLUMNS,
    DerivedHeadRule,
    derived_head_summary,
    extract_inflected_head_templates,
    extract_lemma_head_args2,
)
from polmorfex.pipeline.item_deferral import (
    DEFERRED_ITEMS_KEY,
    ITEM_DEFERRAL_SPECS,
    ITEMS_COLUMNS,
    ITEMS_TABLE,
    DeferredItem,
    split_broken_items,
)
from polmorfex.pipeline.kaikki_en_cleanup import (
    ALTERNATIVE_COLUMNS,
    ALTERNATIVES_KEY,
    ALTERNATIVES_TABLE,
    ETYMOLOGY_LONG_COLUMNS,
    ETYMOLOGY_TEMPLATE_COLUMNS,
    ETYMOLOGY_TEMPLATES_KEY,
    ETYMOLOGY_TEMPLATES_TABLE,
    FORM_COLUMNS,
    HEAD_ARG1_TAGS,
    HEAD_ARG_TAGS_KEY,
    INFLECTED_PART,
    INFLECTION_EXCEPTIONS_COLUMNS,
    INFLECTION_EXCEPTIONS_TABLE,
    INFLECTION_TEMPLATE_COLUMN,
    INFLECTION_TEMPLATE_KEY,
    KAIKKI_EN_SOURCE,
    PARADIGM_COLUMNS,
    PARADIGM_KEY,
    PARADIGM_MISMATCH_REASON,
    PARADIGM_PART,
    RECORDS_PART,
    alternative_cells,
    etymology_templates_summary,
    inflection_template_summary,
    kaikki_en_deferral_hit,
    long_etymology_cells,
    paradigm_mismatch,
    paradigm_summary,
    predict_inflection_template,
    strip_head_arg_tags,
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
from polmorfex.pipeline.obserwatorium_uw_cleanup import (
    UW_JSON_COLUMNS,
    UW_KEY,
    UW_REDIRECTS_PART,
    UW_TABLE_COLUMNS,
    UwIndex,
    uw_columns,
    uw_metadata,
    uw_record_row,
    uw_redirect_row,
)
from polmorfex.pipeline.pl_cleanup import (
    PL_DEFERRED_COLUMNS,
    PL_DEFERRED_KEY,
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
    encode_pl_etymology_links,
    split_malformed_forms,
    split_malformed_gloss,
    split_pl_links,
)
from polmorfex.pipeline.pl_compaction import compact_pl_cells
from polmorfex.pipeline.plwordnet_cleanup import (
    PLWN_ENTRY_COLUMNS,
    PLWN_SYNSET_COLUMNS,
    PlWordNetEntryWriter,
    PlWordNetSynsetWriter,
)
from polmorfex.pipeline.related_cleanup import (
    COLLOCATION_SEPARATOR,
    COLLOCATION_TEMPLATES_COLUMNS,
    COLLOCATION_TEMPLATES_JSON_COLUMNS,
    DEFERRED_RELATED_COLLOCATIONS_COLUMNS,
    DEFERRED_RELATED_COLLOCATIONS_JSON_COLUMNS,
    MAX_REPEAT_DISTANCE,
    RELATED_COLLOCATIONS_COLUMNS,
    RELATED_COLLOCATIONS_JSON_COLUMNS,
    RELATED_COLUMNS,
    RELATED_EQUAL_SENSE_MARKER,
    RELATED_JSON_COLUMNS,
    RELATED_KEY,
    RELATED_PHRASES_COLUMNS,
    RELATED_REPEATS_COLUMNS,
    RELATED_SOURCE_COLUMNS,
    RELATED_TAGS_SCHEMA_COLUMNS,
    RELATED_TAGS_SCHEMA_JSON_COLUMNS,
    RelatedCollocationRow,
    RelatedNotes,
    RelatedPhrase,
    RelatedRow,
    collocation_deferral,
    collocation_pattern,
    collocation_template,
    extract_related_rows,
)
from polmorfex.pipeline.row_compaction import (
    LEXEMES_KEY,
    ROW_COMPACTION_KEY,
)
from polmorfex.pipeline.sample_words import (
    in_sample,
    row_words,
    sample_key,
)
from polmorfex.pipeline.sense_coverage import decode_sense
from polmorfex.pipeline.sense_id import (
    SPLIT_ID_COLUMNS_KEY,
    SplitIdSpec,
    expand_column_names,
    expand_row_values,
    split_id_metadata,
)
from polmorfex.pipeline.shared_cells import (
    SHARED_CELLS_KEY,
    SharedCells,
    fold_names,
)
from polmorfex.pipeline.singleton_lists import (
    AMBIGUOUS_MAPPED_REASON,
    COMPACT_BOOL_COLUMNS_KEY,
    COMPACT_SENSE_INDEX_KEY,
    CONSTANT_COLUMNS_KEY,
    DEDUPLICATED_ROWS_KEY,
    DEFER_METADATA_COLUMNS,
    DEFERRED_DIRNAME,
    DEFERRED_SPLIT_COLUMN_REASON,
    DEFERRED_SPLIT_VALUE_REASON,
    DERIVED_PREFIX_COLUMNS_KEY,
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
    cell_has_non_null,
    collapse_uniform_row,
    compact_sense_index_cell,
    drop_columns,
    expand_columns,
    expand_labelled_columns,
    filter_row_values,
    filter_unwrapped_labelled,
    filter_unwrapped_objects,
    missing_required_hits,
    non_constant_hits,
    self_form_of_hits,
    shape_constant_hits,
    sparse_hits,
    spread_unwrapped_labelled,
    spread_unwrapped_objects,
    unwrap_row,
)
from polmorfex.pipeline.text_cleanup import (
    TextCleanupSpec,
    TextCleanupStats,
    clean_text_row,
    clear_placeholders,
)
from polmorfex.pipeline.unisegments_cleanup import (
    COMPACT_COLUMNS,
    COMPACT_FEATURES_KEY,
    UNISEGMENTS_SOURCE,
    compact_row,
    unisegments_deferral_hit,
)

if TYPE_CHECKING:
    import re
    from collections.abc import Mapping, Sequence
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.lifted_tables.row import Row
    from polmorfex.pipeline.row_compaction import RowCompactor


_ITEM_TABLE_COLUMNS = {**PL_DEFERRED_COLUMNS, ITEMS_TABLE: ITEMS_COLUMNS}


def open_writer(
    stack: ExitStack, target: Path, columns: list[str]
) -> SampledTsvWriter:
    """Open a ``SampledTsvWriter`` for ``target`` and its sample."""
    return SampledTsvWriter(
        stack,
        (target, target.with_name(f"sample_{target.name}")),
        columns,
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
    if TOKEN_ROWS_SUMMARY_KEY in filtered:
        tokens = filtered[TOKEN_ROWS_SUMMARY_KEY]
        filtered[TOKEN_ROWS_SUMMARY_KEY] = {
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
    entry["json_columns"] = [val_col] if spec.json_encoded else []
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
        if spec.long_format_column:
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
    constant: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Return the summary dictionary of ``etymology_nodes.tsv``."""
    entry = writer.summary(root)
    cols = [col for col in ETYMOLOGY_NODE_COLUMNS if col not in constant]
    for column in constant:
        entry[f"default_{column}"] = json.loads(
            ETYMOLOGY_NODE_DEFAULTS[column]
        )
    if constant:
        entry["bytes"] = writer.path.stat().st_size
        sample_entry = entry["sample_file"]
        if isinstance(sample_entry, dict):
            sample_entry["columns"] = [
                col for col in sample_entry["columns"] if col not in constant
            ]
            sample_entry["bytes"] = writer.sample_path.stat().st_size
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
    conditional_defaults: tuple[ConditionalDefault, ...]
    row_folder: RowFolder | None
    shared_cells: SharedCells | None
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
    forms_si_replaced: dict[str, int]
    head_exc_writers: dict[str, SampledTsvWriter]
    head_matched: dict[str, int]
    dedup_removed: dict[tuple[str, str], int]
    dedup_affected: dict[tuple[str, str], int]
    tmpl_filtered_removed: dict[tuple[str, str], int]
    tmpl_filtered_affected: dict[tuple[str, str], int]
    etymology_nodes: dict[str, SampledTsvWriter]
    etymology_nodes_rows: dict[str, int]
    etymology_nodes_paths: dict[str, Path]
    etymology_nodes_varying: dict[str, set[str]]
    etymology_links: dict[str, SampledTsvWriter]
    etymology_links_rows: dict[str, int]
    deferred_links: dict[str, SampledTsvWriter]
    alternatives: dict[str, SampledTsvWriter]
    long_etymology: dict[str, SampledTsvWriter]
    inflection_exceptions: dict[str, SampledTsvWriter]
    related_writers: dict[str, SampledTsvWriter]
    related_rows_count: dict[str, int]
    related_phrases_writers: dict[str, SampledTsvWriter]
    related_repeats_writers: dict[str, SampledTsvWriter]
    related_lists: dict[str, tuple[str, dict[str, int]]]
    related_poorer: dict[str, int]
    related_tags_writers: dict[str, SampledTsvWriter]
    related_tags_ids: dict[str, dict[str, str]]
    related_colloc_writers: dict[str, SampledTsvWriter]
    colloc_template_writers: dict[str, SampledTsvWriter]
    colloc_template_ids: dict[str, dict[str, str]]
    related_colloc_affected: dict[str, int]
    related_colloc_items: dict[str, int]
    related_colloc_deferred_writers: dict[str, SampledTsvWriter]
    related_colloc_deferred_reasons: dict[str, dict[str, int]]
    related_colloc_deferred_by_cols: dict[str, dict[str, int]]
    related_notes: dict[str, RelatedNotes]
    pl_form_stats: dict[str, PlFormCleanupStats]
    pl_ety_writers: dict[str, SampledTsvWriter]
    pl_ety_rows: dict[str, int]
    pl_ety_link_writers: dict[str, SampledTsvWriter]
    pl_ety_link_rows: dict[str, int]
    pl_deferred: dict[tuple[str, str], SampledTsvWriter]
    pl_deferred_reasons: dict[tuple[str, str], dict[str, int]]
    text_cleanup_stats: dict[str, TextCleanupStats]
    seen_rows: dict[str, set[bytes]]
    dropped_dup_rows: dict[str, int]
    companion_writers: dict[tuple[str, str], SampledTsvWriter]
    dict_writers: dict[tuple[str, str], SampledTsvWriter]
    derived_exceptions: dict[str, SampledTsvWriter]
    shared_writers: dict[str, SampledTsvWriter]
    shared_ids: dict[tuple[str, ...], str]
    dict_ids: dict[tuple[str, str], dict[str, str]]
    mapped_values: dict[tuple[str, str], dict[str, str]]
    uw_index: UwIndex | None = None
    uw_writers: dict[str, dict[str, SampledTsvWriter]] = field(
        default_factory=dict
    )
    ccpl_context: CcplTokenContext | None = None
    row_compactor: RowCompactor | None = None
    lexemes: dict[str, SampledTsvWriter] = field(default_factory=dict)

    def _deferral_trigger(
        self,
        processed: dict[str, str],
        ccpl_context: CcplTokenContext | None = None,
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
        if self.source == CCPL_SOURCE:
            return ccpl_deferral_hit(processed, ccpl_context)
        return "", ()

    @staticmethod
    def _split_deferral(
        processed: dict[str, str], split: TableSplit
    ) -> tuple[str, tuple[str, ...]]:
        """Check split-level constants, deferred values, and columns."""
        if bad_const := non_constant_hits(
            processed, dict(split.constant_columns)
        ):
            return NON_CONSTANT_REASON, bad_const
        if val_hits := tuple(
            col
            for col, val in split.defer_values
            if processed.get(col, "") == val
        ):
            return DEFERRED_SPLIT_VALUE_REASON, val_hits
        if col_hits := tuple(
            col
            for col in split.defer_non_null_columns
            if cell_has_non_null(processed.get(col, ""))
        ):
            return DEFERRED_SPLIT_COLUMN_REASON, col_hits
        return "", ()

    def _prepare_row(
        self,
        row: dict[str, str],
        ccpl_context: CcplTokenContext | None = None,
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
        reason, defer_cols = self._deferral_trigger(processed, ccpl_context)
        if not defer_cols and self.text_cleanup is not None:
            processed, _ = clear_placeholders(processed, self.text_cleanup)
        matched_split = None if defer_cols else self._matching_split(processed)
        if matched_split is not None:
            reason, defer_cols = self._split_deferral(processed, matched_split)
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
            return (
                col not in split.empty_columns
                and col not in split.defer_non_null_columns
            )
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

    def _is_paradigm(self, part: str) -> bool:
        """Return whether ``part`` stores no regular paradigm."""
        return (
            self.source == KAIKKI_EN_SOURCE
            and part == PARADIGM_PART
            and set(PARADIGM_COLUMNS) <= set(self.active_columns)
        )

    def _is_records(self, part: str, *columns: str) -> bool:
        """Return whether ``part`` is the records table with them."""
        return (
            self.source == KAIKKI_EN_SOURCE
            and part == RECORDS_PART
            and set(columns) <= set(self.active_columns)
        )

    def _strips_head_tags(self, part: str) -> bool:
        """Return whether ``args.1`` tags are left out of ``part``."""
        return self._is_records(part, "senses.tags", "head_templates.args.1")

    def _derives_inflection(self, part: str) -> bool:
        """Return whether the inflection template name is derived."""
        return self._is_records(
            part,
            INFLECTION_TEMPLATE_COLUMN,
            "forms.tags",
            "head_templates.args.1",
        )

    def _moves_etymology(self, part: str) -> bool:
        """Return whether templates are stored in their own table."""
        return self.clean_etymology and self._is_records(
            part, *ETYMOLOGY_TEMPLATE_COLUMNS
        )

    def _relocated(self, part: str) -> tuple[str, ...]:
        """Return columns still cleaned but not stored in ``part``."""
        columns: list[str] = []
        if self._derives_inflection(part):
            columns.append(INFLECTION_TEMPLATE_COLUMN)
        if self._moves_etymology(part):
            columns.extend(ETYMOLOGY_TEMPLATE_COLUMNS)
        return tuple(columns)

    def _derived_elsewhere(self, part: str) -> list[str]:
        """Return columns which other tables or rules restore."""
        dropped = list(self._relocated(part))
        if part not in self.splits:
            dropped.extend(self._derived_head_cols_for(part))
        if self._is_paradigm(part):
            dropped.extend(PARADIGM_COLUMNS)
        return dropped

    def _columns_for(self, part: str) -> list[str]:
        """Return active TSV columns for ``part``."""
        columns = self._kept_columns_for(part)
        if self.uw_index is not None:
            return uw_columns(part, columns)
        return columns

    def _kept_columns_for(self, part: str) -> list[str]:
        """Return the columns of ``part`` before the UW cleanup."""
        dropped = self._derived_elsewhere(part)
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
                    *split.defer_non_null_columns,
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
        if self.row_compactor is not None:
            rule = self.row_compactor.rules.lexemes
            return rule.stored_columns(self.active_columns)
        return self.active_columns

    def _omitted_for(self, part: str) -> tuple[str, ...]:
        """Return all omitted columns for ``part``."""
        if split := self.splits.get(part):
            return (
                *self.sparse,
                *split.empty_columns,
                *split.defer_non_null_columns,
            )
        return self.sparse

    def _plwn_columns(self) -> list[str]:
        """Return physical header columns when normalizing plWordNet."""
        if isinstance(self.plwn_writer, PlWordNetSynsetWriter):
            return list(PLWN_SYNSET_COLUMNS)
        return list(PLWN_ENTRY_COLUMNS)

    def _compacts(self) -> bool:
        """Return whether rows are stored without derivable values."""
        return self.source == UNISEGMENTS_SOURCE

    def _header(self, part_cols: list[str]) -> list[str]:
        """Return the header of an active table with ``part_cols``."""
        if self.plwn_writer is not None:
            return self._plwn_columns()
        if self._compacts():
            return list(COMPACT_COLUMNS)
        return self._stored_names(part_cols)

    def _source_deferral(
        self, processed: dict[str, str], nodes: tuple[EtymologyNode, ...]
    ) -> tuple[str, tuple[str, ...]]:
        """Run the checks which one source has of its own."""
        if self.source == KAIKKI_EN_SOURCE:
            return kaikki_en_deferral_hit(processed, nodes)
        if self._compacts():
            return unisegments_deferral_hit(processed, self.active_columns)
        return "", ()

    def _check_post_prepare_deferral(
        self, part: str, processed: dict[str, str]
    ) -> tuple[tuple[EtymologyNode, ...], str, tuple[str, ...]]:
        """Run etymology, derived-prefix, and mapped-column checks."""
        ety_nodes, bad_ety = self._check_etymology(processed)
        if bad_ety:
            return (), UNPARSABLE_ETYMOLOGY_REASON, bad_ety
        if mod_cols := deferred_etymology_modifier_columns(ety_nodes):
            return (), ETYMOLOGY_NODE_MODIFIER_REASON, mod_cols
        reason, hits = self._source_deferral(processed, ety_nodes)
        if hits:
            return (), reason, hits
        if bad_forms := self._paradigm_mismatch(processed):
            return (), PARADIGM_MISMATCH_REASON, bad_forms
        self._validate_derived_prefixes(processed)
        if bad_mapped := self._check_mapped_for_row(part, processed):
            return (), AMBIGUOUS_MAPPED_REASON, bad_mapped
        return ety_nodes, "", ()

    def _paradigm_mismatch(self, processed: dict[str, str]) -> tuple[str, ...]:
        """Check a paradigm row as it looks after form cleanup."""
        split = self._matching_split(processed)
        if split is None or not self._is_paradigm(split.table_name):
            return ()
        row = processed
        if self.form_deferral:
            row, _ = split_deferred_forms(row, self.form_deferral)
        if self.form_header_rule:
            row, _, _ = extract_form_headers(row, self.form_header_rule)
        return paradigm_mismatch(row)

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
        processed, reason, defer_cols = self._prepare_row(
            row, self.ccpl_context
        )
        ety_nodes: tuple[EtymologyNode, ...] = ()
        if not defer_cols:
            ety_nodes, reason, defer_cols = self._check_post_prepare_deferral(
                part, processed
            )
            if defer_cols:
                processed = row
        if defer_cols:
            self._write_deferred(
                stack,
                (part, target),
                (processed, reason, defer_cols),
                (sampled, word),
            )
            return
        compacted = self._compact_row(stack, (part, target), processed)
        if compacted is None:
            return
        processed = compacted
        active_part = part
        active_target = target
        if matched_split := self._matching_split(processed):
            active_part = matched_split.table_name
            active_target = target.with_name(f"{active_part}{TSV_SUFFIX}")
        part_cols = self._columns_for(active_part)
        if active_part not in self.active:
            self.active[active_part] = open_writer(
                stack,
                active_target,
                self._header(part_cols),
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
        self._write_long_etymology(
            stack,
            (active_part, active_target),
            (writer.rows + 1, processed, ety_nodes),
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
            else self._stored_values(
                stack, (active_part, active_target), part_cols, processed
            )
        )
        if self._compacts():
            values = tuple(compact_row(processed).values())
        writer.write_public(
            values,
            self._public_row(writer, values),
            sampled=sampled,
            key=word,
        )

    def _compact_row(
        self, stack: ExitStack, location: tuple[str, Path], row: dict[str, str]
    ) -> dict[str, str] | None:
        """Return the stored form of ``row``, or None if left out.

        Its lexeme is written if this is the first row that has it.
        """
        if self.row_compactor is None:
            return row
        compacted = self.row_compactor.compact(row)
        if compacted is None:
            return None
        if lexeme := self.row_compactor.intern_lexeme(compacted):
            rule = self.row_compactor.rules.lexemes
            writer = self._sidecar_writer(
                stack,
                self.lexemes,
                location,
                (rule.name, (rule.key_column, *rule.columns)),
            )
            lemma = lexeme[1]
            self._write_row(writer, lexeme, (in_sample([lemma]), lemma))
        return compacted

    def _apply_compaction_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach the rules of the row compactor and its lexemes."""
        if self.row_compactor is None:
            return
        rule = self.row_compactor.rules.lexemes
        summary[ROW_COMPACTION_KEY] = {
            **self.row_compactor.summary(),
            LEXEMES_KEY: {
                **self.lexemes[part].summary(self.root),
                "columns": [rule.key_column, *rule.columns],
                "json_columns": [],
                "key_column": rule.key_column,
                "source_columns": self.active_columns,
            },
        }

    def _stored_names(self, columns: list[str]) -> list[str]:
        """Return the names of the written ``columns``."""
        names = expand_column_names(columns, self.split_ids)
        if self.shared_cells is None:
            return names
        return fold_names(names, self.shared_cells)

    def _stored_values(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        columns: list[str],
        row: dict[str, str],
    ) -> tuple[str, ...]:
        """Return the written cells, storing the shared ones once."""
        values = expand_row_values(columns, row, self.split_ids)
        spec = self.shared_cells
        if spec is None:
            return values
        names = expand_column_names(columns, self.split_ids)
        cells = dict(zip(names, values, strict=True))
        shared = tuple(cells[name] for name in spec.columns)
        number = self.shared_ids.get(shared)
        if number is None:
            number = self.shared_ids[shared] = str(len(self.shared_ids) + 1)
            writer = self._sidecar_writer(
                stack,
                self.shared_writers,
                location,
                (spec.table_name, (spec.key_column, *spec.columns)),
            )
            word = cells[spec.word_column]
            self._write_row(
                writer, (number, *shared), (in_sample([word]), word)
            )
        cells[spec.key_column] = number
        return tuple(cells[name] for name in fold_names(names, spec))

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
            writer = self._sidecar_writer(
                stack,
                self.derived_exceptions,
                (part, target),
                (EXCEPTIONS_TABLE, EXCEPTIONS_COLUMNS),
            )
            words = row_words(self.source, kept.row, self.json_columns)
            self._write_row(
                writer,
                values,
                (in_sample(words), sample_key(words, kept.key)),
            )

    def _is_duplicate_row(self, part: str, row: Mapping[str, str]) -> bool:
        """Return whether an identical row was seen for ``part``.

        Only 128-bit digests are kept, as the rows of a dictionary of
        forms take gigabytes. Cells are escaped, so they have no tabs.
        """
        line = "\t".join([row[col] for col in self.columns])
        sig = blake2b(line.encode(), digest_size=16).digest()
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
        part_cols_set = {*part_cols, *self._relocated(active_part)}
        if self.form_header_rule and self._part_has_col(
            active_part, "forms.form"
        ):
            processed = self._extract_form_headers(
                stack,
                (active_part, active_target),
                (record_row, processed),
                sampling,
            )
        self._write_alternatives(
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
        processed = self._defer_pl_items(
            stack,
            (active_part, active_target),
            (record_row, processed),
            sampling,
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
        # Last user of the full list of forms: it may shorten it.
        self._compact_pl_cells(processed)
        self._compact_sense_index_cell(processed, part_cols_set)
        self._extract_derived_heads(
            stack,
            (active_part, active_target),
            (record_row, processed),
            sampling,
        )
        self._compact_records(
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

    def _compact_records(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> None:
        """Drop derivable values, keeping the inflection exceptions."""
        part = location[0]
        record_row, row = record
        if self._derives_inflection(part):
            actual = row.get(INFLECTION_TEMPLATE_COLUMN, "")
            if actual != predict_inflection_template(row):
                writer = self._sidecar_writer(
                    stack,
                    self.inflection_exceptions,
                    location,
                    (
                        INFLECTION_EXCEPTIONS_TABLE,
                        INFLECTION_EXCEPTIONS_COLUMNS,
                    ),
                )
                values = (str(record_row), actual)
                self._write_row(writer, values, sampling)
        if self._strips_head_tags(part):
            row["senses.tags"] = strip_head_arg_tags(row)

    def _write_long_etymology(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[int, dict[str, str], tuple[EtymologyNode, ...]],
        sampling: tuple[bool, str],
    ) -> None:
        """Stream the templates which the node table does not hold."""
        part = location[0]
        record_row, row, nodes = payload
        if not self._moves_etymology(part):
            return
        etymon = next(
            (n.template_name for n in nodes if n.template_index == 0), ""
        )
        for cells in long_etymology_cells(row, etymon):
            writer = self._sidecar_writer(
                stack,
                self.long_etymology,
                location,
                (ETYMOLOGY_TEMPLATES_TABLE, ETYMOLOGY_LONG_COLUMNS),
            )
            values = (str(record_row), *cells)
            self._write_row(writer, values, sampling)

    def _clean_uw(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> dict[str, str]:
        """Resolve UW references and write their long tables."""
        record_row, row = record
        if self.uw_index is None:
            return row
        if location[0] == UW_REDIRECTS_PART:
            return uw_redirect_row(row, self.uw_index)
        cells, tables = uw_record_row(row, self.uw_index)
        for name, rows in tables.items():
            writer = self._sidecar_writer(
                stack,
                self.uw_writers.setdefault(name, {}),
                location,
                (name, UW_TABLE_COLUMNS[name]),
            )
            for values in rows:
                self._write_row(writer, (str(record_row), *values), sampling)
        return cells

    def _write_alternatives(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> None:
        """Stream the forms outside the columns to a long table."""
        part = location[0]
        record_row, row = record
        if not (
            self._is_paradigm(part)
            or (self.source == KAIKKI_EN_SOURCE and part == INFLECTED_PART)
        ):
            return
        if not (cells := alternative_cells(row, part)):
            return
        writer = self._sidecar_writer(
            stack,
            self.alternatives,
            location,
            (
                ALTERNATIVES_TABLE,
                (self._alternatives_key(part), *ALTERNATIVE_COLUMNS),
            ),
        )
        for form, tags in cells:
            values = (str(record_row), form, tags)
            self._write_row(writer, values, sampling)

    @staticmethod
    def _alternatives_key(part: str) -> str:
        """Return the row-key column of an alternatives table."""
        return "record_row" if part == PARADIGM_PART else "inflected_row"

    def _count_placeholders(
        self, active_part: str, row: Mapping[str, str], part_cols: list[str]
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
        """Compact boolean flags, JSON strings, and default values."""
        encode_defaults(self.conditional_defaults, row)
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

    def _companion_writer(
        self,
        stack: ExitStack,
        wkey: tuple[str, str],
        active_target: Path,
        spec: CompanionTableSpec,
        comp_cols: list[str],
    ) -> SampledTsvWriter:
        """Return the companion writer, opening the table once."""
        if wkey not in self.companion_writers:
            target = active_target.with_name(f"{spec.table_name}{TSV_SUFFIX}")
            self.companion_writers[wkey] = open_writer(
                stack,
                target,
                expand_column_names(comp_cols, self.split_ids),
            )
        return self.companion_writers[wkey]

    def _companion_row_key(
        self,
        record_row: int,
        processed: dict[str, str],
        spec: CompanionTableSpec,
    ) -> str:
        """Return the companion key: row number or source cell."""
        return (
            str(record_row)
            if spec.key_column in ROW_KEY_COLUMNS
            else processed.get(spec.key_column, "")
        )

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
        for spec, val_cols in self._companions_for(part):
            empty_vals = {"", spec.default_value}
            if not any(
                processed.get(col, "") not in empty_vals for col in val_cols
            ):
                continue
            wkey = (part, spec.table_name)
            if spec.long_format_column:
                val_col = val_cols[0]
                raw_items = processed.get(val_col, "")
                items = json.loads(raw_items) if raw_items else []
                if not items:
                    continue
                comp_cols = [spec.key_column, spec.long_format_column]
                writer = self._companion_writer(
                    stack, wkey, active_target, spec, comp_cols
                )
                row_key = self._companion_row_key(record_row, processed, spec)
                for item in items:
                    pair = (row_key, json_text(item))
                    self._write_row(writer, pair, sampling)
                continue
            comp_cols = [spec.key_column, *spec.context_columns, *val_cols]
            writer = self._companion_writer(
                stack, wkey, active_target, spec, comp_cols
            )
            row_key = self._companion_row_key(record_row, processed, spec)
            comp_row = {
                spec.key_column: row_key,
                **{c: processed.get(c, "") for c in spec.context_columns},
                **{c: processed.get(c, "") for c in val_cols},
            }
            values = expand_row_values(comp_cols, comp_row, self.split_ids)
            self._write_row(writer, values, sampling)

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
            header = self._header(self._columns_for(part))
            self.active[part] = open_writer(stack, target, header)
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
        varying = self.etymology_nodes_varying.setdefault(part, set())
        for node in nodes:
            values = node.to_cells(record_row)
            cells = dict(zip(ETYMOLOGY_NODE_COLUMNS, values, strict=True))
            varying.update(
                column
                for column, default in ETYMOLOGY_NODE_DEFAULTS.items()
                if cells[column] != default
            )
            self._write_row(writer, values, sampling)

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
        if deferred := [x for x in link_rows if x.without_language]:
            self._write_deferred_links(
                stack, (part, active_target), (record_row, deferred), sampling
            )
        link_rows = tuple(x for x in link_rows if not x.without_language)
        if not link_rows:
            return
        writer = self._sidecar_writer(
            stack,
            self.etymology_links,
            (part, active_target),
            ("etymology_links", ETYMOLOGY_LINK_COLUMNS),
        )
        self.etymology_links_rows[part] = (
            self.etymology_links_rows.get(part, 0) + 1
        )
        for link in link_rows:
            values = link.to_cells(record_row)
            self._write_row(writer, values, sampling)

    def _write_deferred_links(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[int, list[EtymologyLinkRow]],
        sampling: tuple[bool, str],
    ) -> None:
        """Stream links naming no language to the deferred TSV."""
        part, active_target = location
        record_row, links = payload
        deferred_target = (
            self.root / DEFERRED_DIRNAME / active_target.relative_to(self.root)
        )
        writer = self._sidecar_writer(
            stack,
            self.deferred_links,
            (part, deferred_target),
            (
                "etymology_links",
                (*DEFERRED_LINK_COLUMNS, *DEFER_METADATA_COLUMNS),
            ),
        )
        for link in links:
            values = (
                *link.to_deferred_cells(record_row),
                LINK_WITHOUT_LANGUAGE_REASON,
                "anchor",
            )
            self._write_row(writer, values, sampling)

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

    def _dedup_available_cols(
        self, part: str, part_cols: set[str]
    ) -> set[str]:
        """Return columns visible to dedup filtering for ``part``."""
        comp_cols = {
            col for _, cols in self._companions_for(part) for col in cols
        }
        available = part_cols | comp_cols
        if self.clean_etymology and self._part_has_col(
            part, "etymology_links"
        ):
            available.add("etymology_links")
        if self.forms_sense_index_rule and self._part_has_col(
            part, self.forms_sense_index_rule.target_column
        ):
            available.add(self.forms_sense_index_rule.target_column)
        if self.clean_related:
            available.update(RELATED_SOURCE_COLUMNS)
        if self.clean_pl_etymology:
            available.add("etymology_links")
        return available

    def _deduplicate_lists(
        self, part: str, row: dict[str, str], part_cols: set[str]
    ) -> dict[str, str]:
        """Deduplicate configured list groups in ``part_cols``."""
        available = self._dedup_available_cols(part, part_cols)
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

    @staticmethod
    def _dict_key(part: str, spec: DictionaryColumnSpec) -> tuple[str, str]:
        """Return writer/ID map key for ``spec`` in ``part``."""
        if spec.share_with_splits:
            return "", spec.column
        return part, spec.column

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
        part = location[0]
        record_row, row = record
        exc_cell, matched = extract_forms_source_exception(row, rule)
        if matched:
            self.forms_source_matched[part] = (
                self.forms_source_matched.get(part, 0) + 1
            )
            return
        if exc_cell is None:
            return
        writer = self._sidecar_writer(
            stack,
            self.forms_source_exc_writers,
            location,
            (rule.exceptions_table, FORMS_SOURCE_EXCEPTION_COLUMNS),
        )
        values = (str(record_row), exc_cell)
        self._write_row(writer, values, sampling)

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
        headword = row.get("word", "")
        known_word, lists = self.related_lists.get(part, ("", {}))
        if headword != known_word:
            lists = {}
            self.related_lists[part] = (headword, lists)
        split = extract_related_rows(row)
        if split.deferred:
            self._write_pl_deferred(
                stack, location, (record_row, split.deferred), sampling
            )
        self.related_poorer[part] = (
            self.related_poorer.get(part, 0) + split.poorer
        )
        acc = self.related_notes.setdefault(part, RelatedNotes())
        acc.self_references += split.notes.self_references
        if split.collocations:
            self._write_related_collocations(
                stack,
                (part, active_target),
                (record_row, row, split.collocations),
                sampling,
            )
        if split.phrases:
            self._write_related_phrases(
                stack, location, (record_row, split.phrases), sampling
            )
        if not split.related:
            return
        source_row = lists.get(split.key)
        if source_row is None:
            lists[split.key] = record_row
            self._write_related_list(
                stack, location, (record_row, split.related), sampling
            )
            return
        if record_row - source_row > MAX_REPEAT_DISTANCE:
            msg = f"Repeated related list too far back at {record_row}"
            raise ValueError(msg)
        writer = self._sidecar_writer(
            stack,
            self.related_repeats_writers,
            location,
            ("related_repeats", RELATED_REPEATS_COLUMNS),
        )
        self._write_row(writer, (str(record_row), str(source_row)), sampling)

    def _write_related_phrases(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[int, list[RelatedPhrase]],
        sampling: tuple[bool, str],
    ) -> None:
        """Write the untagged phrases of one record."""
        record_row, phrases = payload
        writer = self._sidecar_writer(
            stack,
            self.related_phrases_writers,
            location,
            ("related_phrases", RELATED_PHRASES_COLUMNS),
        )
        for phrase in phrases:
            self._write_row(writer, phrase.to_cells(record_row), sampling)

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
        rel_writer = self._sidecar_writer(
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
            self._write_row(rel_writer, values, sampling)

    def _write_related_collocations(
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
            col_writer = self._sidecar_writer(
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
            self._write_collocation_fragments(
                stack,
                location,
                (record_row, row, active_items),
                (col_writer, sampling),
            )
        if deferred_items:
            if part not in self.related_colloc_deferred_writers:
                fname = self._sidecar_name(
                    part, f"related_collocations{TSV_SUFFIX}"
                )
                deferred_target = (
                    self.root
                    / DEFERRED_DIRNAME
                    / active_target.relative_to(self.root).with_name(fname)
                )
                self.related_colloc_deferred_writers[part] = open_writer(
                    stack,
                    deferred_target,
                    list(DEFERRED_RELATED_COLLOCATIONS_COLUMNS),
                )
            def_writer = self.related_colloc_deferred_writers[part]
            reasons = self.related_colloc_deferred_reasons.setdefault(part, {})
            by_cols = self.related_colloc_deferred_by_cols.setdefault(part, {})
            for col_item, reason, defer_cols in deferred_items:
                values = col_item.to_deferred_cells(
                    record_row, reason, defer_cols
                )
                self._write_row(def_writer, values, sampling)
                reasons[reason] = reasons.get(reason, 0) + 1
                cols_text = ",".join(defer_cols)
                by_cols[cols_text] = by_cols.get(cols_text, 0) + 1

    def _write_collocation_fragments(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[int, dict[str, str], list[RelatedCollocationRow]],
        output: tuple[SampledTsvWriter, tuple[bool, str]],
    ) -> None:
        """Write one template row per fragment of the collocations."""
        record_row, row, items = payload
        writer, sampling = output
        headword = str(json.loads(row.get("word", "") or '""'))
        forms = json.loads(row.get("forms.form", "") or "[]")
        pattern = collocation_pattern([headword, *map(str, forms)])
        for number, item in enumerate(items):
            if number:
                self._write_row(writer, (str(record_row), "", ""), sampling)
            for fragment in item.text.split(COLLOCATION_SEPARATOR):
                template, form = collocation_template(
                    fragment, headword, pattern
                )
                template_id = self._intern_template(stack, location, template)
                values = (
                    str(record_row),
                    template_id,
                    json_text(form) if form else "",
                )
                self._write_row(writer, values, sampling)

    def _intern_template(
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
        writer = self._sidecar_writer(
            stack,
            self.colloc_template_writers,
            (part, active_target),
            ("collocation_templates", COLLOCATION_TEMPLATES_COLUMNS),
        )
        pair = (item_id, json_text(template))
        writer.write_public(
            pair,
            self._public_row(writer, pair),
            sampled=True,
            key=item_id,
        )
        return item_id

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

    def _defer_pl_items(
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
        if self.clean_pl_etymology:
            cell, links = split_pl_links(row.get("etymology_links", ""))
            row = {**row, "etymology_links": cell}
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
        if (spec := ITEM_DEFERRAL_SPECS.get(self.source)) is None:
            return row
        row, items = split_broken_items(row, spec)
        if items:
            self._write_pl_deferred(
                stack, location, (record_row, items), sampling
            )
        return row

    def _write_pl_deferred(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[int, Sequence[PlDeferred | DeferredItem]],
        sampling: tuple[bool, str],
    ) -> None:
        """Stream broken items to their deferred TSVs."""
        part, active_target = location
        record_row, items = payload
        for item in items:
            key = (part, item.table)
            if key not in self.pl_deferred:
                fname = self._sidecar_name(part, f"{item.table}{TSV_SUFFIX}")
                target = (
                    self.root
                    / DEFERRED_DIRNAME
                    / active_target.relative_to(self.root).with_name(fname)
                )
                self.pl_deferred[key] = open_writer(
                    stack, target, list(_ITEM_TABLE_COLUMNS[item.table])
                )
            self._write_row(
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
            entry = writer.summary(self.root)
            columns = list(_ITEM_TABLE_COLUMNS[table])
            entry["columns"] = columns
            # Only the Kaikki PL items hold JSON values.
            entry["json_columns"] = (
                [] if table == ITEMS_TABLE else columns[1:-2]
            )
            entry["reasons"] = dict(
                sorted(self.pl_deferred_reasons[owner, table].items())
            )
            entries[table] = entry
        if items := entries.pop(ITEMS_TABLE, None):
            summary[DEFERRED_ITEMS_KEY] = items
        if entries:
            summary[PL_DEFERRED_KEY] = entries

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
        part = location[0]
        record_row, row = record
        text_cell = row.get("etymology_texts", "")
        if text_cell:
            writer = self._sidecar_writer(
                stack,
                self.pl_ety_writers,
                location,
                ("etymology", PL_ETYMOLOGY_COLUMNS),
            )
            self.pl_ety_rows[part] = self.pl_ety_rows.get(part, 0) + 1
            values = (str(record_row), text_cell)
            self._write_row(writer, values, sampling)
        link_rows = encode_pl_etymology_links(row.get("etymology_links", ""))
        if link_rows:
            lwriter = self._sidecar_writer(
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
                self._write_row(lwriter, lvals, sampling)

    def _compact_pl_cells(self, row: dict[str, str]) -> None:
        """Shorten the Kaikki PL cells that can be rebuilt."""
        if self.clean_pl_forms:
            compact_pl_cells(row)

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
        part = location[0]
        if rule is None or not self._part_has_col(part, rule.target_column):
            return
        record_row, row = record
        exc_cell, matched = extract_forms_sense_index_exception(row, rule)
        if matched:
            self.forms_si_matched[part] = (
                self.forms_si_matched.get(part, 0) + 1
            )
            if row[rule.target_column] != row[rule.source_column]:
                self.forms_si_replaced[part] = (
                    self.forms_si_replaced.get(part, 0) + 1
                )
            return
        if exc_cell is None:
            return
        writer = self._sidecar_writer(
            stack,
            self.forms_si_exc_writers,
            location,
            (rule.exceptions_table, FORMS_SENSE_INDEX_EXCEPTION_COLUMNS),
        )
        values = (str(record_row), exc_cell)
        self._write_row(writer, values, sampling)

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
        extract = (
            extract_lemma_head_args2
            if rule.columns == LEMMA_HEAD_COLUMNS
            else extract_inflected_head_templates
        )
        exc_cell, matched = extract(row)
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
        self._write_row(writer, values, sampling)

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
        reasons = self.deferred_forms_reasons.setdefault(part, {})
        self.deferred_forms_rows[part] = (
            self.deferred_forms_rows.get(part, 0) + 1
        )
        for item in items:
            values = item.to_cells(record_row, row)
            self._write_row(writer, values, sampling)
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
        part = location[0]
        record_row, items = payload
        writer = self._sidecar_writer(
            stack,
            self.form_headers,
            location,
            (rule.table_name, FORM_HEADER_COLUMNS),
        )
        self.form_headers_rows[part] = self.form_headers_rows.get(part, 0) + 1
        for item in items:
            values = item.to_cells(record_row)
            self._write_row(writer, values, sampling)

    def _public_row(
        self, writer: SampledTsvWriter, values: tuple[str, ...]
    ) -> list[str] | None:
        """Return the sample row matching ``writer.sample_columns``."""
        if not self.public:
            return None
        if len(writer.sample_columns) > len(values):
            return [*values, self.source]
        return list(values)

    def _write_row(
        self,
        writer: SampledTsvWriter,
        values: tuple[str, ...],
        sampling: tuple[bool, str],
    ) -> None:
        """Write ``values`` to ``writer`` and to its public sample."""
        sampled, key = sampling
        writer.write_public(
            values,
            self._public_row(writer, values),
            sampled=sampled,
            key=key,
        )

    def _sidecar_writer(
        self,
        stack: ExitStack,
        writers: dict[str, SampledTsvWriter],
        location: tuple[str, Path],
        table: tuple[str, Sequence[str]],
    ) -> SampledTsvWriter:
        """Return the sidecar writer of ``part``, opening it once."""
        part, active_target = location
        name, columns = table
        if part not in writers:
            fname = self._sidecar_name(part, f"{name}{TSV_SUFFIX}")
            writers[part] = open_writer(
                stack, active_target.with_name(fname), list(columns)
            )
        return writers[part]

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
                constant=self._constant_node_columns(part),
            )
        self._apply_etymology_links_metadata(summary, part)
        self._apply_related_metadata(summary, part)
        self._apply_pl_etymology_metadata(summary, part)
        self._apply_pl_deferred_metadata(summary, part)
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
        self._apply_paradigm_metadata(summary, part)
        self._apply_compaction_metadata(summary, part)
        self._apply_uw_metadata(summary, part)
        _ = part_cols_set
        return summary

    def _apply_uw_metadata(self, summary: dict[str, Any], part: str) -> None:
        """Attach the UW long tables and how to read them back."""
        if self.uw_index is None:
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
                name: writers[part].summary(self.root)
                for name, writers in self.uw_writers.items()
                if part in writers
            },
        )

    def _apply_paradigm_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach the paradigm rule and the alternatives table."""
        if self._is_paradigm(part):
            summary[PARADIGM_KEY] = paradigm_summary()
        if self._strips_head_tags(part):
            summary[HEAD_ARG_TAGS_KEY] = {
                arg: sorted(tags) for arg, tags in HEAD_ARG1_TAGS.items()
            }
        if self._derives_inflection(part):
            rule = inflection_template_summary()
            if exc_writer := self.inflection_exceptions.get(part):
                exc = exc_writer.summary(self.root)
                exc["columns"] = list(INFLECTION_EXCEPTIONS_COLUMNS)
                exc["json_columns"] = [INFLECTION_TEMPLATE_COLUMN]
                rule["exceptions_file"] = exc
            summary[INFLECTION_TEMPLATE_KEY] = rule
        if self._moves_etymology(part):
            entry = etymology_templates_summary()
            if long_writer := self.long_etymology.get(part):
                entry |= long_writer.summary(self.root)
                entry["columns"] = list(ETYMOLOGY_LONG_COLUMNS)
                entry["json_columns"] = list(ETYMOLOGY_LONG_COLUMNS[2:])
            summary[ETYMOLOGY_TEMPLATES_KEY] = entry
        if writer := self.alternatives.get(part):
            key = self._alternatives_key(part)
            entry = writer.summary(self.root)
            entry["columns"] = [key, *ALTERNATIVE_COLUMNS]
            entry["json_columns"] = list(ALTERNATIVE_COLUMNS)
            entry["key_column"] = key
            entry["restored_columns"] = (
                list(FORM_COLUMNS)
                if self._is_paradigm(part)
                else ["forms.form", "forms.source", "forms.tags"]
            )
            summary[ALTERNATIVES_KEY] = entry

    def active_summary(
        self, part: str, base_lifted: dict[str, Any]
    ) -> dict[str, Any]:
        """Return the summary dictionary of one active table."""
        part_cols = self._columns_for(part)
        relocated = self._relocated(part)
        part_cols_set = {*part_cols, *relocated}
        omitted = self._omitted_for(part)
        if part in self.alternatives and not self._is_paradigm(part):
            kept = {"forms.form", "forms.source", "forms.tags"}
            omitted = tuple(col for col in omitted if col not in kept)
        part_consts = self._constants_for(part)
        raw_objs = filter_unwrapped_objects(self.unwrapped_objs, omitted)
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
                *relocated,
                *(PARADIGM_COLUMNS if self._is_paradigm(part) else ()),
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
        summary["columns"] = self._stored_names(part_cols)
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
        self._apply_shared_metadata(summary, part)
        self._apply_column_metadata(summary, part, part_cols_set)
        summary.update(lifted_meta)
        if self._compacts():
            summary[COMPACT_FEATURES_KEY] = {"restored_columns": part_cols}
            summary["columns"] = list(COMPACT_COLUMNS)
            summary["json_columns"] = []
        return self._finish_active_summary(summary, part, part_cols_set)

    def _apply_shared_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach the table of the shared cells."""
        spec = self.shared_cells
        if spec is None or part not in self.shared_writers:
            return
        entry = self.shared_writers[part].summary(self.root)
        entry["columns"] = [spec.key_column, *spec.columns]
        entry["json_columns"] = [
            name for name in spec.columns if name in summary["json_columns"]
        ]
        entry["key_column"] = spec.key_column
        entry["value_columns"] = list(spec.columns)
        summary[SHARED_CELLS_KEY] = entry

    def _apply_derived_row_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach metadata of left out rows and derived columns."""
        if self.row_folder is not None:
            entry = self.row_folder.metadata()
            if exc_writer := self.derived_exceptions.get(part):
                exc = exc_writer.summary(self.root)
                exc["columns"] = list(EXCEPTIONS_COLUMNS)
                exc["json_columns"] = []
                entry[EXCEPTIONS_FILE_KEY] = exc
            summary[DERIVED_ROWS_KEY] = entry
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
            "default_target_lang": PL_ETYMOLOGY_LINK_DEFAULT_LANG,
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

    def _related_file(
        self,
        writer: SampledTsvWriter,
        columns: tuple[str, ...],
        json_columns: tuple[str, ...],
    ) -> dict[str, Any]:
        """Describe one sidecar table of ``related``."""
        entry = writer.summary(self.root)
        entry["columns"] = list(columns)
        entry["json_columns"] = list(json_columns)
        return entry

    def _collocations_entry(self, part: str) -> dict[str, Any]:
        """Describe the active and deferred collocation tables."""
        colloc_writer = self.related_colloc_writers.get(part)
        colloc_def_writer = self.related_colloc_deferred_writers.get(part)
        colloc_entry: dict[str, Any] = {}
        if colloc_writer is not None:
            colloc_entry.update(colloc_writer.summary(self.root))
            colloc_entry["columns"] = list(RELATED_COLLOCATIONS_COLUMNS)
            colloc_entry["json_columns"] = list(
                RELATED_COLLOCATIONS_JSON_COLUMNS
            )
            colloc_entry["affected_rows"] = self.related_colloc_affected.get(
                part, 0
            )
            colloc_entry["items"] = self.related_colloc_items.get(part, 0)
        if colloc_def_writer is not None:
            def_entry = colloc_def_writer.summary(self.root)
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
            colloc_entry["templates_file"] = self._related_file(
                templates,
                COLLOCATION_TEMPLATES_COLUMNS,
                COLLOCATION_TEMPLATES_JSON_COLUMNS,
            )
        return colloc_entry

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
        if collocations := self._collocations_entry(part):
            entry["collocations_file"] = collocations
        entry["removed_poorer_duplicates"] = self.related_poorer.get(part, 0)
        for name, sidecars, columns, json_columns in (
            (
                "phrases_file",
                self.related_phrases_writers,
                RELATED_PHRASES_COLUMNS,
                ("word",),
            ),
            (
                "repeats_file",
                self.related_repeats_writers,
                RELATED_REPEATS_COLUMNS,
                (),
            ),
        ):
            if sidecar := sidecars.get(part):
                entry[name] = self._related_file(
                    sidecar, columns, json_columns
                )
        if notes := self.related_notes.get(part):
            entry["kept_notes"] = {"self_references": notes.self_references}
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
        if writer := self.deferred_links.get(part):
            entry = writer.summary(self.root)
            entry["columns"] = [
                *DEFERRED_LINK_COLUMNS,
                *DEFER_METADATA_COLUMNS,
            ]
            entry["json_columns"] = list(DEFERRED_LINK_JSON_COLUMNS)
            entry["reasons"] = {LINK_WITHOUT_LANGUAGE_REASON: writer.rows}
            summary[DEFERRED_LINKS_KEY] = entry

    def _constant_node_columns(self, part: str) -> tuple[str, ...]:
        """Return node columns holding only their default cell."""
        varying = self.etymology_nodes_varying.get(part, set())
        return tuple(c for c in ETYMOLOGY_NODE_DEFAULTS if c not in varying)

    def finalize_etymology_nodes(self) -> None:
        """Strip constant node columns after writers close."""
        for part, node_path in self.etymology_nodes_paths.items():
            for column in self._constant_node_columns(part):
                strip_tsv_column(node_path, column)
                strip_tsv_column(
                    node_path.with_name(f"sample_{node_path.name}"), column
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
            entry: dict[str, Any] = exc_writer.summary(self.root)
            entry["columns"] = list(FORMS_SOURCE_EXCEPTION_COLUMNS)
            entry["json_columns"] = [self.forms_source_rule.source_column]
            exc_entry = entry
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
            entry: dict[str, Any] = exc_writer.summary(self.root)
            entry["columns"] = list(FORMS_SENSE_INDEX_EXCEPTION_COLUMNS)
            entry["json_columns"] = [rule.target_column]
            exc_entry = entry
        summary[DERIVED_FORMS_SENSE_INDEX_KEY] = (
            derived_forms_sense_index_summary(
                rule,
                self.forms_si_matched.get(part, 0),
                exc_entry,
                self.forms_si_replaced.get(part, 0),
            )
        )

    def _apply_head_metadata(self, summary: dict[str, Any], part: str) -> None:
        """Attach head-template reconstruction metadata."""
        rule = self.derived_head_rules.get(part)
        if rule is None:
            return
        exc_entry: dict[str, Any] | None = None
        if exc_writer := self.head_exc_writers.get(part):
            entry: dict[str, Any] = exc_writer.summary(self.root)
            exc_cols = [rule.key_column, "head_templates.args.2"]
            exc_json = [c for c in exc_cols if c not in ROW_KEY_COLUMNS]
            entry["columns"] = expand_column_names(exc_cols, self.split_ids)
            entry["json_columns"] = expand_column_names(
                exc_json, self.split_ids
            )
            exc_split = split_id_metadata(exc_cols, self.split_ids)
            if exc_split:
                entry[SPLIT_ID_COLUMNS_KEY] = exc_split
            exc_entry = entry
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
        part_all_cols = self._dedup_available_cols(part, part_cols_set)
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
        if self.conditional_defaults:
            summary[CONDITIONAL_DEFAULTS_KEY] = {
                rule.column: rule.metadata()
                for rule in self.conditional_defaults
            }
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
