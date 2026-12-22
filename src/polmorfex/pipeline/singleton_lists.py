"""Unwrapping of near-singleton JSON list columns in Stage 00b.

A Stage 00b JSON list column qualifies for unwrapping when the share of
multi-element lists among all non-empty lists in full source data is
strictly below 1% (``SINGLETON_THRESHOLD``).

For every qualifying column:
- rows with a multi-element list in at least one qualifying column are
  moved to ``deferred/`` with all original columns preserved and with
  ``defer_reason`` and ``defer_columns`` appended;
- remaining rows have the outer single-element list removed while
  preserving the JSON type of its sole element (empty lists ``[]`` and
  missing cells ``""`` keep their distinct representations).
"""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.ccpl_table.constants import SEGMENT_COLUMNS
from polmorfex.pipeline.lifted_tables.constants import (
    LABEL_VALUES,
    OBSERVATORIUM_SENSE_LABELS,
    PLWN_DC,
    SEPARATOR,
    UD_FEATURES,
)
from polmorfex.pipeline.lifted_tables.functions import part
from polmorfex.pipeline.lifted_tables.join import join_object
from polmorfex.pipeline.lifted_tables.kaikki_keys import (
    KAIKKI_EN_ADMIN_CATEGORIES,
    KAIKKI_EN_ADMIN_CATEGORY_PATTERNS,
    KAIKKI_EN_HEAD_TEMPLATE_ARGS,
    KAIKKI_EN_INFLECTION_TEMPLATE_ARGS,
    KAIKKI_EN_LEMMA_ONLY_COLUMNS,
    KAIKKI_EN_REQUIRED_COLUMNS,
    KAIKKI_EN_SPARSE_COLUMNS,
    KAIKKI_PL_ADMIN_CATEGORIES,
    KAIKKI_PL_CONSTANT_COLUMNS,
    KAIKKI_PL_REQUIRED_COLUMNS,
    KAIKKI_PL_SPARSE_COLUMNS,
)
from polmorfex.pipeline.lifted_tables.spread import spread_object

if TYPE_CHECKING:
    import re
    from collections.abc import Mapping, Sequence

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
SINGLETON_LISTS: dict[str, tuple[str, ...]] = {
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
}
# Nested unwrapping depths (> 1) for singleton-list columns whose
# single element is itself a singleton list (or null).
SINGLETON_LIST_DEPTHS: dict[str, dict[str, int]] = {
    "kaikki_enwiktionary": {
        "senses.form_of.word": 2,
    },
    "kaikki_plwiktionary": {
        "senses.glosses": 2,
    },
}

# Sparse or explicitly deferred columns (CCPL merged-token segments,
# selected Kaikki EN fields, and sparse UniSegments UD_feats).
# Non-null rows move to ``deferred/`` and the columns are omitted from
# active tables.
SPARSE_COLUMNS: dict[str, tuple[str, ...]] = {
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
}

# Columns that must be populated in active tables; rows missing a
# meaningful value move to ``deferred/``, while the columns stay in
# active tables.
REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "kaikki_enwiktionary": KAIKKI_EN_REQUIRED_COLUMNS,
    "kaikki_plwiktionary": KAIKKI_PL_REQUIRED_COLUMNS,
    "obserwatorium_uw": ("headword", "tags.label"),
}

# Columns expected to hold a constant JSON cell in active tables; rows
# with any other value move to ``deferred/`` and the columns are
# omitted from active TSVs (reconstructed in Stage 00c from metadata).
CONSTANT_COLUMNS: dict[str, dict[str, str]] = {
    "kaikki_enwiktionary": {"dataset": "kaikki_enwiktionary"},
    "kaikki_plwiktionary": KAIKKI_PL_CONSTANT_COLUMNS,
    "nkjp1m": {"dataset": "nkjp1m"},
    "obserwatorium_uw": {"dataset": "obserwatorium_uw"},
    "plwordnet": {"dataset": "plwordnet"},
    "wiktionary_prefixes": {"dataset": "wiktionary_prefixes"},
    "wiktionary_suffixes": {"dataset": "wiktionary_suffixes"},
}

# Sources whose exact duplicate lifted rows are skipped in Stage 00b,
# keeping first occurrences in order.
DEDUPLICATE_ROWS: frozenset[str] = frozenset({"obserwatorium_uw"})

# ``(word_col, form_of_col)`` pairs whose identical non-empty values
# indicate self-referential inflected-form errors deferred in 00b.
SELF_FORM_OF_CHECKS: dict[str, tuple[str, str]] = {
    "kaikki_enwiktionary": ("word", "senses.form_of.word"),
}


@dataclass(frozen=True, slots=True)
class ShapeConstantSpec:
    """Column sharing a template column's JSON list/null shape."""

    template_column: str
    leaf_value: str


# Columns whose value is uniquely determined by another active column;
# omitted from active TSV and reconstructed in Stage 00c from metadata.
MAPPED_COLUMNS: dict[str, dict[str, str]] = {
    "kaikki_plwiktionary": {"pos": "pos_title"},
    "nkjp1m": {"cposes": "poses"},
}


@dataclass(frozen=True, slots=True)
class DerivedPrefixSpec:
    """Column derived from ``source.split(separator)[0]``."""

    source: str
    separator: str = ":"


# Columns equal to the prefix of a sibling JSON string column.
DERIVED_PREFIX_COLUMNS: dict[str, dict[str, DerivedPrefixSpec]] = {
    "nkjp1m": {"poses": DerivedPrefixSpec("tags", ":")},
}


@dataclass(frozen=True, slots=True)
class DerivedTemplateSpec:
    """Column equal to ``f"{prefix}{row[source]}"``."""

    source: str
    prefix: str


# Per-source columns derived by prepending a constant prefix to a key.
DERIVED_TEMPLATE_COLUMNS: dict[str, dict[str, DerivedTemplateSpec]] = {
    "plwordnet": {"id": DerivedTemplateSpec("position", "plwn-ent-")},
}

# JSON booleans stored compactly as ``""`` (false) / ``"1"`` (true).
COMPACT_BOOL_COLUMNS: dict[str, tuple[str, ...]] = {
    "nkjp1m": ("nps",),
}

# JSON string scalar columns stored unquoted via TSV escaping.
UNQUOTED_JSON_COLUMNS: dict[str, tuple[str, ...]] = {
    "nkjp1m": ("tokens", "lemmas"),
}

# Columns whose nested JSON list/null shape mirrors a template column
# with a single constant leaf string; omitted from active TSV.
SHAPE_CONSTANT_COLUMNS: dict[str, dict[str, ShapeConstantSpec]] = {
    "kaikki_plwiktionary": {
        "senses.categories.kind": ShapeConstantSpec(
            template_column="senses.categories.name",
            leaf_value="other",
        ),
        "senses.categories.source": ShapeConstantSpec(
            template_column="senses.categories.name",
            leaf_value="w",
        ),
    },
}

# Technical/maintenance values stripped from JSON list cells of active
# rows (deferred rows keep original values).
FILTERED_VALUES: dict[str, dict[str, tuple[str, ...]]] = {
    "kaikki_enwiktionary": {
        "senses.categories.name": KAIKKI_EN_ADMIN_CATEGORIES,
    },
    "kaikki_plwiktionary": {
        "senses.categories.name": KAIKKI_PL_ADMIN_CATEGORIES,
    },
}

# Regex patterns of technical/maintenance values stripped from JSON
# list cells of active rows (deferred rows keep original values).
FILTERED_VALUE_PATTERNS: dict[str, dict[str, tuple[str, ...]]] = {
    "kaikki_enwiktionary": {
        "senses.categories.name": KAIKKI_EN_ADMIN_CATEGORY_PATTERNS,
    },
}

# List columns whose uniform non-empty lists collapse to a single scalar
# value and expand back in Stage 00c using a sibling list's length.
UNIFORM_LISTS: dict[str, tuple[str, ...]] = {
    "kaikki_enwiktionary": ("forms.source",),
    "kaikki_plwiktionary": ("forms.sense_index",),
}

# Active columns where JSON ``"null"`` is stored as ``""``.
EMPTY_NULL_COLUMNS: dict[str, tuple[str, ...]] = {
    "kaikki_enwiktionary": ("senses.form_of.word",),
    "kaikki_plwiktionary": (
        "senses.topics",
        "senses.tags",
        "senses.categories.name",
        "forms.sense_index",
    ),
}

# Active columns where JSON ``"[]"`` is stored as an empty cell ``""``
# (explicitly recorded in SUMMARY.yaml metadata).
EMPTY_LIST_COLUMNS: dict[str, tuple[str, ...]] = {
    "kaikki_plwiktionary": ("senses.categories.name",),
}


@dataclass(frozen=True, slots=True)
class CompactSenseIndexSpec:
    """Rule storing ``<N><suffix>`` sense indices as bare integers."""

    column: str = "senses.sense_index"
    default: str = "1.1"
    suffix: str = ".1"


COMPACT_SENSE_INDEX: dict[str, CompactSenseIndexSpec] = {
    "kaikki_plwiktionary": CompactSenseIndexSpec(),
}


def compact_sense_index_cell(cell: str, spec: CompactSenseIndexSpec) -> str:
    """Encode ``"1.1"`` as ``""`` and ``"<N>.1"`` as bare ``"<N>"``."""
    if not cell:
        return "-"
    if cell == "null":
        return cell
    value = json.loads(cell)
    if not isinstance(value, str) or not value.endswith(spec.suffix):
        msg = f"Unexpected {spec.column} value: {value!r}"
        raise ValueError(msg)
    if value == spec.default:
        return ""
    stem = value.removesuffix(spec.suffix)
    if not stem.isdigit():
        msg = f"Expected numeric prefix in {spec.column}: {value!r}"
        raise ValueError(msg)
    return stem


def expand_sense_index_cell(cell: str, spec: Mapping[str, Any]) -> str:
    """Restore a compact sense index cell to its JSON string form."""
    if not cell:
        return json_text(str(spec["default"]))
    if cell == "-":
        return ""
    if cell == "null":
        return cell
    return json_text(f"{cell}{spec['suffix']}")


# Unwrapped singleton-list columns that become single JSON objects and
# are lifted into per-key columns in active tables.
UNWRAPPED_OBJECTS: dict[str, dict[str, tuple[str, ...]]] = {
    "kaikki_enwiktionary": {
        "head_templates.args": KAIKKI_EN_HEAD_TEMPLATE_ARGS,
        "inflection_templates.args": KAIKKI_EN_INFLECTION_TEMPLATE_ARGS,
    },
}

# Unwrapped singleton-list groups of ``{label, text, html}`` columns
# spread into per-label ``<prefix>.<label>.{text,html}`` columns.
UNWRAPPED_LABELLED: dict[str, dict[str, tuple[str, ...]]] = {
    "obserwatorium_uw": {
        "senses.fields": OBSERVATORIUM_SENSE_LABELS,
    },
}


@dataclass(frozen=True, slots=True)
class TableSplit:
    """Rule routing matching active rows to a narrower sub-table."""

    table_name: str
    required_column: str
    empty_columns: tuple[str, ...] = ()
    exact_values: tuple[tuple[str, str], ...] = ()
    constant_columns: tuple[tuple[str, str], ...] = ()
    column_order: tuple[str, ...] = ()
    defer_values: tuple[tuple[str, str], ...] = ()
    defer_non_null_columns: tuple[str, ...] = ()

    def matches(self, row: Mapping[str, str]) -> bool:
        """Return whether ``row`` belongs to this sub-table."""
        if not cell_has_value(row.get(self.required_column, "")):
            return False
        if any(row.get(col, "") for col in self.empty_columns):
            return False
        return all(row.get(col, "") == val for col, val in self.exact_values)


# Per-source active table split rules evaluated in order.
TABLE_SPLITS: dict[str, tuple[TableSplit, ...]] = {
    "kaikki_enwiktionary": (
        TableSplit(
            table_name="inflected_forms",
            required_column="senses.form_of.word",
            empty_columns=KAIKKI_EN_LEMMA_ONLY_COLUMNS,
            constant_columns=(("dataset", "kaikki_enwiktionary"),),
            column_order=(
                "word",
                "pos",
                "senses.form_of.word",
                "senses.tags",
                "senses.id",
            ),
        ),
        TableSplit(
            table_name="declinable_forms",
            required_column="senses.form_of.word",
            exact_values=(("inflection_templates.name", '"pl-adecl"'),),
            constant_columns=(("inflection_templates.name", '"pl-adecl"'),),
            column_order=(
                "word",
                "pos",
                "senses.form_of.word",
                "senses.tags",
                "senses.id",
                "forms.form",
                "forms.tags",
            ),
            defer_values=(("word", '"kopiący"'),),
            defer_non_null_columns=(
                "etymology_templates.name",
                "etymology_templates.args.1",
                "etymology_templates.args.2",
                "etymology_templates.args.3",
                "etymology_links",
            ),
        ),
    ),
    "obserwatorium_uw": (
        TableSplit(
            table_name="redirects",
            required_column="fields.Odsyłacze.text",
            empty_columns=(
                "fields.Informacja o pochodzeniu jednostki.text",
                "fields.Informacje pozajęzykowe.text",
                "fields.Informacja o rodzimości/obcości jednostki.text",
                "fields.Informacja słowotwórcza.text",
                "senses.fields.Definicja.text",
                "senses.fields.Przykłady użycia.text",
                "senses.fields.Odsyłacze.text",
                "senses.fields.Warianty.text",
            ),
            column_order=(
                "headword",
                "fields.Odsyłacze.text",
                "fields.Informacje dodatkowe.text",
                "tags.label",
            ),
        ),
    ),
    "wiktionary_suffixes": (
        TableSplit(
            table_name="suffix_forms",
            required_column="suffix",
            empty_columns=(
                "variants",
                "meaning_pl",
                "source_languages",
                "etymology_pl",
                "examples",
            ),
            exact_values=(
                ("kind", "suffix_form"),
                ("sources", "en"),
            ),
            constant_columns=(
                ("kind", "suffix_form"),
                ("sources", "en"),
            ),
            column_order=("suffix", "meaning_en"),
        ),
    ),
}


@dataclass(frozen=True, slots=True)
class ListColumnStats:
    """List-cardinality statistics for one JSON column."""

    empty_lists: int = 0
    single_lists: int = 0
    multi_lists: int = 0
    non_lists: int = 0
    element_types: frozenset[str] = frozenset()

    @property
    def non_empty_lists(self) -> int:
        """Return the count of non-empty lists."""
        return self.single_lists + self.multi_lists

    @property
    def multi_ratio(self) -> float:
        """Return multi-element share among non-empty lists."""
        total = self.non_empty_lists
        return self.multi_lists / total if total else 0.0

    @property
    def qualifies(self) -> bool:
        """Return whether the column meets the < 1% unwrapping rule."""
        return (
            self.non_lists == 0
            and self.non_empty_lists > 0
            and self.multi_ratio < SINGLETON_THRESHOLD
        )


def json_text(value: object) -> str:
    """Return ``value`` as compact JSON text."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def singleton_columns_for(
    source: str, columns: Sequence[str]
) -> tuple[str, ...]:
    """Return qualifying singleton-list columns in ``columns``."""
    configured = SINGLETON_LISTS.get(source, ())
    if not configured:
        return ()
    present = set(columns)
    return tuple(name for name in configured if name in present)


def singleton_depths_for(
    source: str, unwrapped: Sequence[str]
) -> dict[str, int]:
    """Return nested unwrapping depths (> 1) among ``unwrapped``."""
    configured = SINGLETON_LIST_DEPTHS.get(source, {})
    if not configured or not unwrapped:
        return {}
    present = set(unwrapped)
    return {
        name: depth
        for name, depth in configured.items()
        if name in present and depth > 1
    }


def sparse_columns_for(source: str, columns: Sequence[str]) -> tuple[str, ...]:
    """Return configured deferred columns present in ``columns``."""
    configured = SPARSE_COLUMNS.get(source, ())
    if not configured:
        return ()
    present = set(columns)
    return tuple(name for name in configured if name in present)


def required_columns_for(
    source: str, columns: Sequence[str]
) -> tuple[str, ...]:
    """Return configured required columns present in ``columns``."""
    configured = REQUIRED_COLUMNS.get(source, ())
    if not configured:
        return ()
    present = set(columns)
    return tuple(name for name in configured if name in present)


def self_form_of_check_for(
    source: str, columns: Sequence[str]
) -> tuple[str, str] | None:
    """Return ``(word, form_of)`` pair to check if both exist."""
    pair = SELF_FORM_OF_CHECKS.get(source)
    if pair is None:
        return None
    present = set(columns)
    if pair[0] in present and pair[1] in present:
        return pair
    return None


def self_form_of_hits(
    row: Mapping[str, str], check: tuple[str, str] | None
) -> tuple[str, ...]:
    """Return self-referential column pair when word equals form_of."""
    if check is None:
        return ()
    word_col, form_of_col = check
    word_cell = row.get(word_col, "")
    form_of_cell = row.get(form_of_col, "")
    if (
        cell_has_value(word_cell)
        and cell_has_value(form_of_cell)
        and word_cell == form_of_cell
    ):
        return check
    return ()


def constant_columns_for(
    source: str, columns: Sequence[str]
) -> dict[str, str]:
    """Return configured constant columns present in ``columns``."""
    configured = CONSTANT_COLUMNS.get(source, {})
    if not configured:
        return {}
    present = set(columns)
    return {
        name: value for name, value in configured.items() if name in present
    }


def non_constant_hits(
    row: Mapping[str, str], constants: Mapping[str, str]
) -> tuple[str, ...]:
    """Return constant columns of ``row`` differing from expected."""
    if not constants:
        return ()
    return tuple(
        col for col, expected in constants.items() if row[col] != expected
    )


def mapped_columns_for(source: str, columns: Sequence[str]) -> dict[str, str]:
    """Return configured mapped ``target -> source`` columns present."""
    configured = MAPPED_COLUMNS.get(source, {})
    if not configured:
        return {}
    present = set(columns)
    return {
        target: src
        for target, src in configured.items()
        if target in present and src in present
    }


def shape_constant_columns_for(
    source: str, columns: Sequence[str]
) -> dict[str, ShapeConstantSpec]:
    """Return configured shape-constant specs whose columns exist."""
    configured = SHAPE_CONSTANT_COLUMNS.get(source, {})
    if not configured:
        return {}
    present = set(columns)
    return {
        col: spec
        for col, spec in configured.items()
        if col in present and spec.template_column in present
    }


def _fill_shape(value: object, leaf_value: str) -> object:
    """Replace non-null leaves in nested lists with ``leaf_value``."""
    if isinstance(value, list):
        return [_fill_shape(item, leaf_value) for item in value]
    if value is None:
        return None
    return leaf_value


def fill_json_shape(template_cell: str, leaf_value: str) -> str:
    """Return a JSON cell mirroring ``template_cell`` with one leaf."""
    if not template_cell:
        return ""
    return json_text(_fill_shape(json.loads(template_cell), leaf_value))


def shape_constant_hits(
    row: Mapping[str, str],
    specs: Mapping[str, ShapeConstantSpec],
) -> tuple[str, ...]:
    """Return shape-constant columns differing from their template."""
    if not specs:
        return ()
    hits: list[str] = []
    for col, spec in specs.items():
        expected = fill_json_shape(row[spec.template_column], spec.leaf_value)
        if row[col] != expected:
            hits.append(col)
    return tuple(hits)


def expand_mapped_cells(
    cells: Mapping[str, str],
    mapped: Mapping[str, Mapping[str, Any]],
) -> dict[str, str]:
    """Restore mapped columns from their source columns and lookup."""
    if not mapped:
        return dict(cells)
    updated = dict(cells)
    for target, spec in mapped.items():
        src_val = updated.get(str(spec["source"]), "")
        lookup: Mapping[str, str] = spec["mapping"]
        if src_val in lookup:
            updated[target] = lookup[src_val]
        elif not src_val:
            updated[target] = ""
        else:
            msg = f"Unmapped source value {src_val!r} for {target!r}"
            raise KeyError(msg)
    return updated


def expand_shape_constants(
    cells: Mapping[str, str],
    specs: Mapping[str, Mapping[str, str]],
) -> dict[str, str]:
    """Restore shape-constant columns from their template columns."""
    if not specs:
        return dict(cells)
    updated = dict(cells)
    for target, spec in specs.items():
        template_cell = updated.get(spec["template"], "")
        updated[target] = fill_json_shape(template_cell, spec["value"])
    return updated


def filtered_values_for(
    source: str, columns: Sequence[str]
) -> dict[str, tuple[str, ...]]:
    """Return configured stripped values for present ``columns``."""
    configured = FILTERED_VALUES.get(source, {})
    if not configured:
        return {}
    present = set(columns)
    return {
        name: values for name, values in configured.items() if name in present
    }


def filtered_value_patterns_for(
    source: str, columns: Sequence[str]
) -> dict[str, tuple[str, ...]]:
    """Return configured stripped regex patterns for ``columns``."""
    configured = FILTERED_VALUE_PATTERNS.get(source, {})
    if not configured:
        return {}
    present = set(columns)
    return {
        name: patterns
        for name, patterns in configured.items()
        if name in present
    }


def uniform_list_columns_for(
    source: str, columns: Sequence[str]
) -> tuple[str, ...]:
    """Return configured uniform-list columns present in ``columns``."""
    configured = UNIFORM_LISTS.get(source, ())
    if not configured:
        return ()
    present = set(columns)
    return tuple(name for name in configured if name in present)


def collapse_uniform_cell(cell: str) -> str:
    """Collapse a non-empty uniform JSON list to its single value."""
    if not cell:
        return ""
    value = json.loads(cell)
    if not isinstance(value, list) or not value:
        return cell
    first = value[0]
    first_type = type(first)
    if all(item == first and type(item) is first_type for item in value[1:]):
        return json_text(first)
    return cell


def collapse_uniform_row(
    row: Mapping[str, str], columns: Sequence[str]
) -> dict[str, str]:
    """Collapse uniform lists in ``columns`` of ``row``."""
    if not columns:
        return dict(row)
    updated = dict(row)
    for col in columns:
        if col in updated:
            updated[col] = collapse_uniform_cell(updated[col])
    return updated


def _sibling_list_length(
    cells: Mapping[str, str],
    column: str,
    list_columns: Mapping[str, Sequence[str]],
) -> int | None:
    """Return the length of a sibling JSON list of ``column``."""
    parent, sep, child = column.rpartition(SEPARATOR)
    if not sep:
        return None
    for key in list_columns.get(parent, ()):
        if key == child:
            continue
        sibling = cells.get(part(parent, key), "")
        if not sibling:
            continue
        parsed = json.loads(sibling)
        if isinstance(parsed, list):
            return len(parsed)
    return None


def expand_uniform_cells(
    cells: Mapping[str, str],
    columns: Sequence[str],
    list_columns: Mapping[str, Sequence[str]] | None = None,
) -> dict[str, str]:
    """Expand collapsed uniform-list scalars back to full JSON lists."""
    if not columns:
        return dict(cells)
    updated = dict(cells)
    lists = list_columns or {}
    for column in columns:
        cell = updated.get(column, "")
        if not cell:
            continue
        parsed = json.loads(cell)
        if isinstance(parsed, list):
            continue
        length = _sibling_list_length(updated, column, lists)
        if length is None:
            msg = (
                f"Cannot expand uniform list column {column!r}: "
                "no sibling list found"
            )
            raise ValueError(msg)
        updated[column] = json_text([parsed] * length)
    return updated


def table_splits_for(
    source: str, active_columns: Sequence[str]
) -> tuple[TableSplit, ...]:
    """Return active sub-table split rules for ``source``."""
    configured = TABLE_SPLITS.get(source, ())
    if not configured:
        return ()
    present = set(active_columns)
    result: list[TableSplit] = []
    for spec in configured:
        if spec.required_column not in present:
            continue
        if any(col not in present for col, _ in spec.exact_values):
            continue
        empty_cols = tuple(c for c in spec.empty_columns if c in present)
        const_cols = tuple(
            (col, val) for col, val in spec.constant_columns if col in present
        )
        defer_vals = tuple(
            (col, val) for col, val in spec.defer_values if col in present
        )
        defer_cols = tuple(
            c for c in spec.defer_non_null_columns if c in present
        )
        result.append(
            TableSplit(
                spec.table_name,
                spec.required_column,
                empty_cols,
                spec.exact_values,
                const_cols,
                spec.column_order,
                defer_vals,
                defer_cols,
            )
        )
    return tuple(result)


def table_split_for(
    source: str, active_columns: Sequence[str]
) -> TableSplit | None:
    """Return the first active sub-table split rule for ``source``."""
    splits = table_splits_for(source, active_columns)
    return splits[0] if splits else None


def _is_excluded(
    item: object,
    excluded: frozenset[str],
    patterns: tuple[re.Pattern[str], ...],
) -> bool:
    """Return whether ``item`` matches an exact value or pattern."""
    if not isinstance(item, str):
        return False
    if item in excluded:
        return True
    return any(pat.match(item) is not None for pat in patterns)


def _strip_values(
    value: object,
    excluded: frozenset[str],
    patterns: tuple[re.Pattern[str], ...] = (),
) -> object:
    """Recursively strip excluded strings from nested lists."""
    if isinstance(value, list):
        return [
            _strip_values(item, excluded, patterns)
            for item in value
            if not _is_excluded(item, excluded, patterns)
        ]
    return value


def filter_cell_values(
    cell: str,
    excluded: frozenset[str],
    patterns: tuple[re.Pattern[str], ...] = (),
) -> str:
    """Strip excluded values and patterns from JSON list ``cell``."""
    if not cell or (not excluded and not patterns):
        return cell
    return json_text(_strip_values(json.loads(cell), excluded, patterns))


def filter_row_values(
    row: Mapping[str, str],
    filtered: Mapping[str, frozenset[str]],
    patterns: Mapping[str, tuple[re.Pattern[str], ...]] | None = None,
) -> dict[str, str]:
    """Strip configured values and patterns from cells of ``row``."""
    pattern_map = patterns or {}
    if not filtered and not pattern_map:
        return dict(row)
    updated = dict(row)
    for col in dict.fromkeys((*filtered, *pattern_map)):
        if col in updated:
            updated[col] = filter_cell_values(
                updated[col],
                filtered.get(col, frozenset()),
                pattern_map.get(col, ()),
            )
    return updated


def _has_non_null(value: object) -> bool:
    """Return whether nested JSON ``value`` has any non-null scalar."""
    if value is None:
        return False
    if isinstance(value, list):
        return any(_has_non_null(item) for item in value)
    if isinstance(value, dict):
        return any(_has_non_null(item) for item in value.values())
    return True


def _has_value(value: object) -> bool:
    """Return whether nested JSON ``value`` has a non-blank scalar."""
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, list):
        return any(_has_value(item) for item in value)
    if isinstance(value, dict):
        return any(_has_value(item) for item in value.values())
    return True


def cell_has_non_null(cell: str) -> bool:
    """Return whether ``cell`` holds any non-empty, non-null value."""
    if not cell or cell in {"null", "[]", "[null]", "{}", "[[]]"}:
        return False
    try:
        value = json.loads(cell)
    except json.JSONDecodeError:
        return True
    return _has_non_null(value)


def cell_has_value(cell: str) -> bool:
    """Return whether ``cell`` holds any non-null, non-blank value."""
    if not cell or cell in {"null", '""', "[]", "[null]", "{}", "[[]]"}:
        return False
    try:
        value = json.loads(cell)
    except json.JSONDecodeError:
        return bool(cell.strip())
    return _has_value(value)


def sparse_hits(
    row: Mapping[str, str], columns: Sequence[str]
) -> tuple[str, ...]:
    """Return sparse ``columns`` of ``row`` with non-null values."""
    if not columns:
        return ()
    return tuple(col for col in columns if cell_has_non_null(row[col]))


def missing_required_hits(
    row: Mapping[str, str], columns: Sequence[str]
) -> tuple[str, ...]:
    """Return required ``columns`` of ``row`` lacking a value."""
    if not columns:
        return ()
    return tuple(col for col in columns if not cell_has_value(row[col]))


def drop_columns(columns: Sequence[str], dropped: Sequence[str]) -> list[str]:
    """Return ``columns`` without any name in ``dropped``."""
    if not dropped:
        return list(columns)
    omitted = set(dropped)
    return [name for name in columns if name not in omitted]


def filter_unwrapped_objects(
    objects: Mapping[str, Sequence[str]], dropped: Sequence[str]
) -> dict[str, tuple[str, ...]]:
    """Remove dropped sparse keys from unwrapped single-object maps."""
    if not objects or not dropped:
        return {name: tuple(keys) for name, keys in objects.items()}
    omitted = set(dropped)
    return {
        name: tuple(key for key in keys if part(name, key) not in omitted)
        for name, keys in objects.items()
    }


def unwrapped_labelled_for(
    source: str, unwrapped: Sequence[str]
) -> dict[str, tuple[str, ...]]:
    """Return configured labelled-group lifts among ``unwrapped``."""
    configured = UNWRAPPED_LABELLED.get(source, {})
    if not configured or not unwrapped:
        return {}
    present = set(unwrapped)
    return {
        prefix: labels
        for prefix, labels in configured.items()
        if all(
            part(prefix, key) in present for key in ("label", *LABEL_VALUES)
        )
    }


def expand_labelled_columns(
    columns: Sequence[str], labelled: Mapping[str, Sequence[str]]
) -> list[str]:
    """Replace ``prefix.{label,text,html}`` with per-label columns."""
    if not labelled:
        return list(columns)
    label_starts = {part(prefix, "label"): prefix for prefix in labelled}
    hidden = {part(prefix, key) for prefix in labelled for key in LABEL_VALUES}
    expanded: list[str] = []
    for name in columns:
        if name in hidden:
            continue
        prefix = label_starts.get(name)
        if prefix is None:
            expanded.append(name)
            continue
        expanded.extend(
            part(part(prefix, label), value)
            for label in labelled[prefix]
            for value in LABEL_VALUES
        )
    return expanded


def filter_unwrapped_labelled(
    labelled: Mapping[str, Sequence[str]], dropped: Sequence[str]
) -> dict[str, tuple[str, ...]]:
    """Keep labels that retain at least one non-dropped value column."""
    if not labelled or not dropped:
        return {name: tuple(labels) for name, labels in labelled.items()}
    omitted = set(dropped)
    return {
        prefix: tuple(
            label
            for label in labels
            if any(
                part(part(prefix, label), value) not in omitted
                for value in LABEL_VALUES
            )
        )
        for prefix, labels in labelled.items()
    }


def _spread_labelled_group(
    row: Mapping[str, str],
    prefix: str,
    labels: Sequence[str],
    out: dict[str, str],
) -> None:
    """Spread one unwrapped labelled triple into ``out``."""
    allowed = set(labels)
    for label in labels:
        for value in LABEL_VALUES:
            out[part(part(prefix, label), value)] = ""
    label_cell = row.get(part(prefix, "label"), "")
    if label_cell in {"", "[]", "null"}:
        return
    lbs = json.loads(label_cell)
    txts = json.loads(row.get(part(prefix, "text"), "[]"))
    htms = json.loads(row.get(part(prefix, "html"), "[]"))
    seen: set[str] = set()
    for lb, tx, ht in zip(lbs, txts, htms, strict=True):
        if not isinstance(lb, str) or lb not in allowed or lb in seen:
            msg = f"Unexpected or duplicate sense label {lb!r} in {prefix!r}"
            raise ValueError(msg)
        seen.add(lb)
        if tx is not None:
            out[part(part(prefix, lb), "text")] = json_text(tx)
        if ht is not None:
            out[part(part(prefix, lb), "html")] = json_text(ht)


def spread_unwrapped_labelled(
    row: Mapping[str, str], labelled: Mapping[str, Sequence[str]]
) -> dict[str, str]:
    """Spread unwrapped ``{label, text, html}`` groups into columns."""
    if not labelled:
        return dict(row)
    replaced = {
        part(prefix, key)
        for prefix in labelled
        for key in ("label", *LABEL_VALUES)
    }
    out = {name: cell for name, cell in row.items() if name not in replaced}
    for prefix, labels in labelled.items():
        _spread_labelled_group(row, prefix, labels, out)
    return out


def join_unwrapped_labelled(
    cells: Mapping[str, str], labelled: Mapping[str, Sequence[str]]
) -> dict[str, str]:
    """Rebuild unwrapped labelled triples from per-label columns."""
    if not labelled:
        return dict(cells)
    updated = dict(cells)
    for prefix, labels in labelled.items():
        out_labels: list[str] = []
        out_texts: list[object] = []
        out_htmls: list[object] = []
        for label in labels:
            text_cell = updated.get(part(part(prefix, label), "text"), "")
            html_cell = updated.get(part(part(prefix, label), "html"), "")
            if not text_cell and not html_cell:
                continue
            out_labels.append(label)
            out_texts.append(json.loads(text_cell) if text_cell else None)
            out_htmls.append(json.loads(html_cell) if html_cell else None)
        if out_labels:
            updated[part(prefix, "label")] = json_text(out_labels)
            updated[part(prefix, "text")] = json_text(out_texts)
            updated[part(prefix, "html")] = json_text(out_htmls)
        else:
            updated[part(prefix, "label")] = "[]"
            updated[part(prefix, "text")] = "[]"
            updated[part(prefix, "html")] = "[]"
    return updated


def unwrap_cell(cell: str, depth: int = 1) -> tuple[str, bool]:
    """Unwrap ``depth`` levels of one JSON list cell.

    Returns ``(new_cell, is_multi)``. Missing cells (``""``) and empty
    lists (``"[]"``) stay unchanged; single-element lists lose the outer
    list while preserving the JSON type of their sole element (``null``
    at inner levels stays ``"null"``); lists with two or more elements
    return the original cell with ``is_multi=True``.
    """
    if not cell:
        return "", False
    current = cell
    for level in range(depth):
        value = json.loads(current)
        if level > 0 and value is None:
            return "null", False
        if not isinstance(value, list):
            msg = f"Expected a JSON list cell for unwrapping, got: {cell!r}"
            raise TypeError(msg)
        count = len(value)
        if count == 0:
            return "[]", False
        if count == 1:
            current = json_text(value[0])
            continue
        return cell, True
    return current, False


def unwrap_row(
    row: Mapping[str, str],
    columns: Sequence[str],
    depths: Mapping[str, int] | None = None,
) -> tuple[dict[str, str], tuple[str, ...]]:
    """Unwrap singleton-list ``columns`` of ``row`` or mark it deferred.

    When at least one qualifying column holds a multi-element list, the
    original row is returned untouched together with all triggering
    column names.
    """
    if not columns:
        return dict(row), ()
    depth_map = depths or {}
    unwrapped: dict[str, str] = {}
    multi: list[str] = []
    for column in columns:
        new_cell, is_multi = unwrap_cell(row[column], depth_map.get(column, 1))
        if is_multi:
            multi.append(column)
        else:
            unwrapped[column] = new_cell
    if multi:
        return dict(row), tuple(multi)
    return {**row, **unwrapped}, ()


def rewrap_cell(cell: str, depth: int = 1) -> str:
    """Restore a JSON list cell from its unwrapped representation."""
    if not cell or cell == "[]":
        return cell
    current = cell
    for _ in range(depth - 1):
        if current != "null":
            current = f"[{current}]"
    return f"[{current}]"


def _has_non_empty_sibling(
    cells: Mapping[str, str],
    column: str,
    unwrapped: set[str],
    list_columns: Mapping[str, Sequence[str]],
) -> bool:
    """Return whether a lifted-list sibling holds a non-empty value."""
    parent = column.partition(SEPARATOR)[0]
    if parent not in list_columns:
        return False
    prefix = f"{parent}{SEPARATOR}"
    return any(
        other != column
        and other.startswith(prefix)
        and cells.get(other, "") not in {"", "[]"}
        for other in unwrapped
    )


def rewrap_cells(
    cells: Mapping[str, str],
    columns: Sequence[str],
    list_columns: Mapping[str, Sequence[str]] | None = None,
    depths: Mapping[str, int] | None = None,
) -> dict[str, str]:
    """Restore unwrapped singleton-list ``columns`` in ``cells``.

    When ``cell == "[]"`` belongs to a lifted list whose sibling column
    holds a non-empty singleton value, ``"[]"`` is that sole element and
    rewraps to ``"[[]]"`` instead of an empty outer list.
    """
    if not columns:
        return dict(cells)
    updated = dict(cells)
    lists = list_columns or {}
    depth_map = depths or {}
    unwrapped_set = set(columns)
    for column in columns:
        if column not in updated:
            continue
        cell = updated[column]
        depth = depth_map.get(column, 1)
        if cell == "[]" and _has_non_empty_sibling(
            cells, column, unwrapped_set, lists
        ):
            updated[column] = "[[]]"
        else:
            updated[column] = rewrap_cell(cell, depth)
    return updated


def unwrapped_objects_for(
    source: str, unwrapped: Sequence[str]
) -> dict[str, tuple[str, ...]]:
    """Return configured single-object lifts among ``unwrapped``."""
    configured = UNWRAPPED_OBJECTS.get(source, {})
    if not configured or not unwrapped:
        return {}
    present = set(unwrapped)
    return {name: keys for name, keys in configured.items() if name in present}


def expand_columns(
    columns: Sequence[str], objects: Mapping[str, Sequence[str]]
) -> list[str]:
    """Replace each object column in ``columns`` with its keys."""
    if not objects:
        return list(columns)
    expanded: list[str] = []
    for name in columns:
        keys = objects.get(name)
        if keys is None:
            expanded.append(name)
        else:
            expanded.extend(part(name, key) for key in keys)
    return expanded


def spread_unwrapped_objects(
    row: Mapping[str, str], objects: Mapping[str, Sequence[str]]
) -> dict[str, str]:
    """Spread unwrapped single-object columns of ``row`` into keys."""
    if not objects:
        return dict(row)
    out: dict[str, str] = {}
    for name, cell in row.items():
        keys = objects.get(name)
        if keys is None:
            out[name] = cell
        elif not cell:
            for key in keys:
                out[part(name, key)] = ""
        else:
            spread_object(name, cell, tuple(keys), (), out)
    return out


def join_unwrapped_objects(
    cells: Mapping[str, str],
    objects: Mapping[str, Sequence[str]],
    list_columns: Mapping[str, Sequence[str]] | None = None,
) -> dict[str, str]:
    """Rebuild unwrapped single-object columns from their key columns.

    When all key columns are empty, an empty object ``"{}"`` is told
    apart from an absent parent list by checking sibling columns of the
    same lifted list in ``list_columns``.
    """
    if not objects:
        return dict(cells)
    updated = dict(cells)
    lists = list_columns or {}
    for name, keys in objects.items():
        text = join_object(updated, name, keys)
        if text == "{}":
            parent, sep, child = name.rpartition(SEPARATOR)
            siblings = lists.get(parent) if sep else None
            if siblings and not any(
                updated.get(part(parent, key), "")
                for key in siblings
                if key != child
            ):
                text = ""
        updated[name] = text
    return updated
