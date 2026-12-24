"""Constants and data tables for Stage 00b singleton-list unwrapping."""

from polmorfex.core.source_registry import (
    SourceRegistry,
    SourceSet,
)

DEFERRED_DIRNAME = "deferred"
UNWRAPPED_LISTS_KEY = "unwrapped_lists"
UNWRAPPED_LIST_DEPTHS_KEY = "unwrapped_list_depths"
UNWRAPPED_OBJECTS_KEY = "unwrapped_objects"
UNWRAPPED_LABELLED_KEY = "unwrapped_labelled"
SPARSE_COLUMNS_KEY = "dropped_sparse_columns"
REQUIRED_COLUMNS_KEY = "required_columns"
CONSTANT_COLUMNS_KEY = "constant_columns"
MAPPED_COLUMNS_KEY = "mapped_columns"
DERIVED_PREFIX_COLUMNS_KEY = "derived_prefix_columns"
DERIVED_TEMPLATE_COLUMNS_KEY = "derived_template_columns"
COMPACT_BOOL_COLUMNS_KEY = "compact_bool_columns"
UNQUOTED_JSON_COLUMNS_KEY = "unquoted_json_columns"
SHAPE_CONSTANT_COLUMNS_KEY = "shape_constant_columns"
DEDUPLICATED_ROWS_KEY = "deduplicated_rows"
FILTERED_VALUES_KEY = "filtered_values"
FILTERED_VALUE_PATTERNS_KEY = "filtered_value_patterns"
UNIFORM_LISTS_KEY = "collapsed_uniform_lists"
EMPTY_NULL_COLUMNS_KEY = "empty_null_columns"
EMPTY_LIST_COLUMNS_KEY = "empty_list_columns"
COMPACT_SENSE_INDEX_KEY = "compact_sense_index"
DEFER_REASON_COLUMN = "defer_reason"
DEFER_COLUMNS_COLUMN = "defer_columns"
DEFER_METADATA_COLUMNS = (DEFER_REASON_COLUMN, DEFER_COLUMNS_COLUMN)
MULTI_ELEMENT_REASON = "multi_element_list"
SPARSE_COLUMN_REASON = "sparse_column"
MISSING_REQUIRED_REASON = "missing_required_column"
NON_CONSTANT_REASON = "non_constant_column"
DEFERRED_SPLIT_VALUE_REASON = "deferred_split_value"
DEFERRED_SPLIT_COLUMN_REASON = "deferred_split_column"
AMBIGUOUS_MAPPED_REASON = "ambiguous_mapped_column"
SELF_FORM_OF_REASON = "self_referential_form_of"
SINGLETON_THRESHOLD = 0.01
SPARSE_NULL_THRESHOLD = 0.99

# Sparse UniSegments UD_feats deferred to ``deferred/`` and omitted
# from active tables (including the 6 features removed after Stage 00b
# cleanup: AdpType, Clitic, NumForm, NumType, PrepCase, Variant).
UNISEGMENTS_SPARSE: tuple[str, ...] = (
    "annotation_json.UD_feats.AdpType",
    "annotation_json.UD_feats.Clitic",
    "annotation_json.UD_feats.ConjType",
    "annotation_json.UD_feats.Number[psor]",
    "annotation_json.UD_feats.NumForm",
    "annotation_json.UD_feats.NumType",
    "annotation_json.UD_feats.Poss",
    "annotation_json.UD_feats.PrepCase",
    "annotation_json.UD_feats.Variant",
    "annotation_json.UD_feats.VerbType",
)

SINGLETON_LISTS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "SINGLETON_LISTS",
    {},
)

# Nested unwrapping depths (> 1) for singleton-list columns whose
# single element is itself a singleton list (or null).
SINGLETON_LIST_DEPTHS: SourceRegistry[dict[str, int]] = SourceRegistry(
    "SINGLETON_LIST_DEPTHS",
    {},
)

# Sparse or explicitly deferred columns (CCPL merged-token segments,
# selected Kaikki EN fields, and sparse UniSegments UD_feats).
# Non-null rows move to ``deferred/`` and the columns are omitted from
# active tables.
SPARSE_COLUMNS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "SPARSE_COLUMNS",
    {},
)

# Columns that must be populated in active tables; rows missing a
# meaningful value move to ``deferred/``, while the columns stay in
# active tables.
REQUIRED_COLUMNS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "REQUIRED_COLUMNS",
    {},
)

# Columns expected to hold a constant JSON cell in active tables; rows
# with any other value move to ``deferred/`` and the columns are
# omitted from active TSVs (reconstructed in Stage 00c from metadata).
CONSTANT_COLUMNS: SourceRegistry[dict[str, str]] = SourceRegistry(
    "CONSTANT_COLUMNS",
    {},
)

# Sources whose exact duplicate lifted rows are skipped in Stage 00b,
# keeping first occurrences in order.
DEDUPLICATE_ROWS: SourceSet = SourceSet("DEDUPLICATE_ROWS")

# ``(word_col, form_of_col)`` pairs whose identical non-empty values
# indicate self-referential inflected-form errors deferred in 00b.
SELF_FORM_OF_CHECKS: SourceRegistry[tuple[str, str]] = SourceRegistry(
    "SELF_FORM_OF_CHECKS",
    {},
)

# Columns whose value is uniquely determined by another active column;
# omitted from active TSV and reconstructed in Stage 00c from metadata.
MAPPED_COLUMNS: SourceRegistry[dict[str, str]] = SourceRegistry(
    "MAPPED_COLUMNS",
    {},
)

# JSON booleans stored compactly as ``""`` (false) / ``"1"`` (true).
COMPACT_BOOL_COLUMNS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "COMPACT_BOOL_COLUMNS",
    {},
)

# JSON string scalar columns stored unquoted via TSV escaping.
UNQUOTED_JSON_COLUMNS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "UNQUOTED_JSON_COLUMNS",
    {},
)

# Technical/maintenance values stripped from JSON list cells of active
# rows (deferred rows keep original values).
FILTERED_VALUES: SourceRegistry[dict[str, tuple[str, ...]]] = SourceRegistry(
    "FILTERED_VALUES",
    {},
)

# Regex patterns of technical/maintenance values stripped from JSON
# list cells of active rows (deferred rows keep original values).
FILTERED_VALUE_PATTERNS: SourceRegistry[dict[str, tuple[str, ...]]] = (
    SourceRegistry(
        "FILTERED_VALUE_PATTERNS",
        {},
    )
)

# List columns whose uniform non-empty lists collapse to a single scalar
# value and expand back in Stage 00c using a sibling list's length.
UNIFORM_LISTS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "UNIFORM_LISTS",
    {},
)

# Active columns where JSON ``"null"`` is stored as ``""``.
EMPTY_NULL_COLUMNS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "EMPTY_NULL_COLUMNS",
    {},
)

# Active columns where JSON ``"[]"`` is stored as an empty cell ``""``
# (explicitly recorded in SUMMARY.yaml metadata).
EMPTY_LIST_COLUMNS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "EMPTY_LIST_COLUMNS",
    {},
)

# Unwrapped singleton-list columns that become single JSON objects and
# are lifted into per-key columns in active tables.
UNWRAPPED_OBJECTS: SourceRegistry[dict[str, tuple[str, ...]]] = SourceRegistry(
    "UNWRAPPED_OBJECTS",
    {},
)

# Unwrapped singleton-list groups of ``{label, text, html}`` columns
# spread into per-label ``<prefix>.<label>.{text,html}`` columns.
UNWRAPPED_LABELLED: SourceRegistry[dict[str, tuple[str, ...]]] = (
    SourceRegistry(
        "UNWRAPPED_LABELLED",
        {},
    )
)

__all__ = [
    "AMBIGUOUS_MAPPED_REASON",
    "COMPACT_BOOL_COLUMNS",
    "COMPACT_BOOL_COLUMNS_KEY",
    "COMPACT_SENSE_INDEX_KEY",
    "CONSTANT_COLUMNS",
    "CONSTANT_COLUMNS_KEY",
    "DEDUPLICATED_ROWS_KEY",
    "DEDUPLICATE_ROWS",
    "DEFERRED_DIRNAME",
    "DEFERRED_SPLIT_COLUMN_REASON",
    "DEFERRED_SPLIT_VALUE_REASON",
    "DEFER_COLUMNS_COLUMN",
    "DEFER_METADATA_COLUMNS",
    "DEFER_REASON_COLUMN",
    "DERIVED_PREFIX_COLUMNS_KEY",
    "DERIVED_TEMPLATE_COLUMNS_KEY",
    "EMPTY_LIST_COLUMNS",
    "EMPTY_LIST_COLUMNS_KEY",
    "EMPTY_NULL_COLUMNS",
    "EMPTY_NULL_COLUMNS_KEY",
    "FILTERED_VALUES",
    "FILTERED_VALUES_KEY",
    "FILTERED_VALUE_PATTERNS",
    "FILTERED_VALUE_PATTERNS_KEY",
    "MAPPED_COLUMNS",
    "MAPPED_COLUMNS_KEY",
    "MISSING_REQUIRED_REASON",
    "MULTI_ELEMENT_REASON",
    "NON_CONSTANT_REASON",
    "REQUIRED_COLUMNS",
    "REQUIRED_COLUMNS_KEY",
    "SELF_FORM_OF_CHECKS",
    "SELF_FORM_OF_REASON",
    "SHAPE_CONSTANT_COLUMNS_KEY",
    "SINGLETON_LISTS",
    "SINGLETON_LIST_DEPTHS",
    "SINGLETON_THRESHOLD",
    "SPARSE_COLUMNS",
    "SPARSE_COLUMNS_KEY",
    "SPARSE_COLUMN_REASON",
    "SPARSE_NULL_THRESHOLD",
    "UNIFORM_LISTS",
    "UNIFORM_LISTS_KEY",
    "UNISEGMENTS_SPARSE",
    "UNQUOTED_JSON_COLUMNS",
    "UNQUOTED_JSON_COLUMNS_KEY",
    "UNWRAPPED_LABELLED",
    "UNWRAPPED_LABELLED_KEY",
    "UNWRAPPED_LISTS_KEY",
    "UNWRAPPED_LIST_DEPTHS_KEY",
    "UNWRAPPED_OBJECTS",
    "UNWRAPPED_OBJECTS_KEY",
]
