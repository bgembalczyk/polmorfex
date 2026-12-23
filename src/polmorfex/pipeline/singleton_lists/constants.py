"""Constants and data tables for Stage 00b singleton-list unwrapping."""

from polmorfex.core.source_flags.registry import (
    SourceRegistry,
    SourceSet,
)
from polmorfex.pipeline.ccpl_table.constants import SEGMENT_COLUMNS
from polmorfex.pipeline.lifted_tables.constants import (
    OBSERVATORIUM_SENSE_LABELS,
    PLWN_DC,
    UD_FEATURES,
)
from polmorfex.pipeline.lifted_tables.kaikki_keys import (
    KAIKKI_EN_ADMIN_CATEGORIES,
    KAIKKI_EN_ADMIN_CATEGORY_PATTERNS,
    KAIKKI_EN_HEAD_TEMPLATE_ARGS,
    KAIKKI_EN_INFLECTION_TEMPLATE_ARGS,
    KAIKKI_EN_REQUIRED_COLUMNS,
    KAIKKI_EN_SPARSE_COLUMNS,
    KAIKKI_PL_ADMIN_CATEGORIES,
    KAIKKI_PL_CONSTANT_COLUMNS,
    KAIKKI_PL_REQUIRED_COLUMNS,
    KAIKKI_PL_SPARSE_COLUMNS,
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
    {
        "ccpl": ("lex.base", "lex.ctag"),
        "kaikki_enwiktionary": (
            "head_templates.name",
            "head_templates.args",
            "inflection_templates.name",
            "inflection_templates.args",
            "senses.tags",
            "senses.id",
            "senses.categories.name",
            "senses.form_of.word",
        ),
        "kaikki_plwiktionary": (
            "etymology_texts",
            "senses.glosses",
            "senses.sense_index",
            "senses.id",
            "senses.topics",
            "senses.tags",
            "senses.categories.name",
            "senses.categories.kind",
            "senses.categories.source",
        ),
        "obserwatorium_uw": (
            "senses.fields.label",
            "senses.fields.text",
            "senses.fields.html",
            "senses.tags.label",
        ),
        "unisegments_metamorphosis": tuple(
            f"annotation_json.UD_feats.{feat}"
            for feat in UD_FEATURES
            if f"annotation_json.UD_feats.{feat}" not in UNISEGMENTS_SPARSE
        ),
    },
)

# Nested unwrapping depths (> 1) for singleton-list columns whose
# single element is itself a singleton list (or null).
SINGLETON_LIST_DEPTHS: SourceRegistry[dict[str, int]] = SourceRegistry(
    "SINGLETON_LIST_DEPTHS",
    {
        "kaikki_enwiktionary": {
            "senses.form_of.word": 2,
        },
        "kaikki_plwiktionary": {
            "senses.glosses": 2,
        },
    },
)

# Sparse or explicitly deferred columns (CCPL merged-token segments,
# selected Kaikki EN fields, and sparse UniSegments UD_feats).
# Non-null rows move to ``deferred/`` and the columns are omitted from
# active tables.
SPARSE_COLUMNS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "SPARSE_COLUMNS",
    {
        "ccpl": SEGMENT_COLUMNS,
        "kaikki_enwiktionary": KAIKKI_EN_SPARSE_COLUMNS,
        "kaikki_plwiktionary": KAIKKI_PL_SPARSE_COLUMNS,
        "obserwatorium_uw": (
            "fields.Wymowa.html",
            "fields.Warianty.text",
            "fields.Warianty.html",
            (
                "fields.Informacja o przyczynie umieszczenia jednostki "
                "w słowniku.text"
            ),
            (
                "fields.Informacja o przyczynie umieszczenia jednostki "
                "w słowniku.html"
            ),
            "fields.Informacja gramatyczna.text",
            "fields.Informacja gramatyczna.html",
            "fields.Informacja o wartościowaniu.html",
            "fields.Informacja o typie kontaktu.html",
            "fields.Informacja frazeologiczna.text",
            "fields.Informacja frazeologiczna.html",
            "fields.Informacja o wartości ekspresywnej jednostki.text",
            "fields.Informacja o wartości ekspresywnej jednostki.html",
            "fields.Kolokacje.html",
            "fields.Przykłady użycia.html",
            "senses.fields.Informacja gramatyczna.text",
            "senses.fields.Informacja gramatyczna.html",
            "senses.fields.Wymowa.text",
            "senses.fields.Wymowa.html",
            "senses.fields.Kolokacje.text",
            "senses.fields.Kolokacje.html",
            "senses.tags.label",
        ),
        "plwordnet": (
            "record.children.children.attributes.note",
            f"record.children.children.attributes.{PLWN_DC}identifier",
            f"record.children.children.attributes.{PLWN_DC}relation",
            "record.children.attributes.note",
            f"record.children.attributes.{PLWN_DC}identifier",
            f"record.children.attributes.{PLWN_DC}relation",
        ),
        "unisegments_metamorphosis": UNISEGMENTS_SPARSE,
    },
)

# Columns that must be populated in active tables; rows missing a
# meaningful value move to ``deferred/``, while the columns stay in
# active tables.
REQUIRED_COLUMNS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "REQUIRED_COLUMNS",
    {
        "kaikki_enwiktionary": KAIKKI_EN_REQUIRED_COLUMNS,
        "kaikki_plwiktionary": KAIKKI_PL_REQUIRED_COLUMNS,
        "obserwatorium_uw": ("headword", "tags.label"),
    },
)

# Columns expected to hold a constant JSON cell in active tables; rows
# with any other value move to ``deferred/`` and the columns are
# omitted from active TSVs (reconstructed in Stage 00c from metadata).
CONSTANT_COLUMNS: SourceRegistry[dict[str, str]] = SourceRegistry(
    "CONSTANT_COLUMNS",
    {
        "kaikki_enwiktionary": {"dataset": "kaikki_enwiktionary"},
        "kaikki_plwiktionary": KAIKKI_PL_CONSTANT_COLUMNS,
        "nkjp1m": {"dataset": "nkjp1m"},
        "obserwatorium_uw": {"dataset": "obserwatorium_uw"},
        "plwordnet": {"dataset": "plwordnet"},
        "wiktionary_prefixes": {"dataset": "wiktionary_prefixes"},
        "wiktionary_suffixes": {"dataset": "wiktionary_suffixes"},
    },
)

# Sources whose exact duplicate lifted rows are skipped in Stage 00b,
# keeping first occurrences in order.
DEDUPLICATE_ROWS: SourceSet = SourceSet(
    "DEDUPLICATE_ROWS", {"obserwatorium_uw"}
)

# ``(word_col, form_of_col)`` pairs whose identical non-empty values
# indicate self-referential inflected-form errors deferred in 00b.
SELF_FORM_OF_CHECKS: SourceRegistry[tuple[str, str]] = SourceRegistry(
    "SELF_FORM_OF_CHECKS",
    {
        "kaikki_enwiktionary": ("word", "senses.form_of.word"),
    },
)

# Columns whose value is uniquely determined by another active column;
# omitted from active TSV and reconstructed in Stage 00c from metadata.
MAPPED_COLUMNS: SourceRegistry[dict[str, str]] = SourceRegistry(
    "MAPPED_COLUMNS",
    {
        "kaikki_plwiktionary": {"pos": "pos_title"},
        "nkjp1m": {"cposes": "poses"},
    },
)

# JSON booleans stored compactly as ``""`` (false) / ``"1"`` (true).
COMPACT_BOOL_COLUMNS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "COMPACT_BOOL_COLUMNS",
    {
        "nkjp1m": ("nps",),
    },
)

# JSON string scalar columns stored unquoted via TSV escaping.
UNQUOTED_JSON_COLUMNS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "UNQUOTED_JSON_COLUMNS",
    {
        "nkjp1m": ("tokens", "lemmas"),
    },
)

# Technical/maintenance values stripped from JSON list cells of active
# rows (deferred rows keep original values).
FILTERED_VALUES: SourceRegistry[dict[str, tuple[str, ...]]] = SourceRegistry(
    "FILTERED_VALUES",
    {
        "kaikki_enwiktionary": {
            "senses.categories.name": KAIKKI_EN_ADMIN_CATEGORIES,
        },
        "kaikki_plwiktionary": {
            "senses.categories.name": KAIKKI_PL_ADMIN_CATEGORIES,
        },
    },
)

# Regex patterns of technical/maintenance values stripped from JSON
# list cells of active rows (deferred rows keep original values).
FILTERED_VALUE_PATTERNS: SourceRegistry[dict[str, tuple[str, ...]]] = (
    SourceRegistry(
        "FILTERED_VALUE_PATTERNS",
        {
            "kaikki_enwiktionary": {
                "senses.categories.name": KAIKKI_EN_ADMIN_CATEGORY_PATTERNS,
            },
        },
    )
)

# List columns whose uniform non-empty lists collapse to a single scalar
# value and expand back in Stage 00c using a sibling list's length.
UNIFORM_LISTS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "UNIFORM_LISTS",
    {
        "kaikki_enwiktionary": ("forms.source",),
        "kaikki_plwiktionary": ("forms.sense_index",),
    },
)

# Active columns where JSON ``"null"`` is stored as ``""``.
EMPTY_NULL_COLUMNS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "EMPTY_NULL_COLUMNS",
    {
        "kaikki_enwiktionary": ("senses.form_of.word",),
        "kaikki_plwiktionary": (
            "senses.topics",
            "senses.tags",
            "senses.categories.name",
            "forms.sense_index",
        ),
    },
)

# Active columns where JSON ``"[]"`` is stored as an empty cell ``""``
# (explicitly recorded in SUMMARY.yaml metadata).
EMPTY_LIST_COLUMNS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "EMPTY_LIST_COLUMNS",
    {
        "kaikki_plwiktionary": ("senses.categories.name",),
    },
)

# Unwrapped singleton-list columns that become single JSON objects and
# are lifted into per-key columns in active tables.
UNWRAPPED_OBJECTS: SourceRegistry[dict[str, tuple[str, ...]]] = SourceRegistry(
    "UNWRAPPED_OBJECTS",
    {
        "kaikki_enwiktionary": {
            "head_templates.args": KAIKKI_EN_HEAD_TEMPLATE_ARGS,
            "inflection_templates.args": KAIKKI_EN_INFLECTION_TEMPLATE_ARGS,
        },
    },
)

# Unwrapped singleton-list groups of ``{label, text, html}`` columns
# spread into per-label ``<prefix>.<label>.{text,html}`` columns.
UNWRAPPED_LABELLED: SourceRegistry[dict[str, tuple[str, ...]]] = (
    SourceRegistry(
        "UNWRAPPED_LABELLED",
        {
            "obserwatorium_uw": {
                "senses.fields": OBSERVATORIUM_SENSE_LABELS,
            },
        },
    )
)
