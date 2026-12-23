"""Stage 00b cleanup helpers for lifted ``forms.*`` columns.

This module isolates malformed inflection-form items (such as
``error-unrecognized-form`` rows produced by ``pl-adecl``) into a
separate deferred TSV table while keeping synchronized active form
lists and preserving inflection-table header context.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import read_tsv_batches_arrow
from polmorfex.core.source_flags.registry import (
    SourceRegistry,
)
from polmorfex.pipeline.sense_id import (
    SPLIT_ID_COLUMNS_KEY,
    key_read_columns,
    key_values_from_batch,
)
from polmorfex.pipeline.singleton_lists import (
    collapse_uniform_cell,
    json_text,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

DEFERRED_FORMS_KEY = "deferred_forms_file"
DICTIONARY_COLUMNS_KEY = "dictionary_columns"
DEDUPLICATED_LISTS_KEY = "deduplicated_lists"
FILTERED_TEMPLATES_KEY = "filtered_templates"
COMPANION_TABLES_KEY = "companion_tables"
DERIVED_FORMS_SOURCE_KEY = "derived_forms_source"
FORMS_SOURCE_EXCEPTION_TABLE = "forms_source_exceptions"
FORMS_SOURCE_EXCEPTION_COLUMNS: tuple[str, str] = (
    "record_row",
    "forms.source",
)
DERIVED_FORMS_SENSE_INDEX_KEY = "derived_forms_sense_index"
FORMS_SENSE_INDEX_EXCEPTION_TABLE = "forms_sense_index_exceptions"
FORMS_SENSE_INDEX_EXCEPTION_COLUMNS: tuple[str, str] = (
    "record_row",
    "forms.sense_index",
)
FORMS_SOURCE_NULL_TAGS = frozenset({"comparative", "superlative", "dialectal"})
ROW_KEY_COLUMNS = frozenset({"record_row", "inflected_row"})
ERROR_FORM_REASON = "error_unrecognized_form"
ORPHANED_HEADER_REASON = "orphaned_table_header"
TABLE_HEADER_TAGS = frozenset({"table-tags", "inflection-template", "class"})

DEFERRED_FORM_COLUMNS: tuple[str, ...] = (
    "record_row",
    "word",
    "pos",
    "senses.id",
    "form_index",
    "form",
    "source",
    "tags",
    "table_tags",
    "inflection_template",
    "table_class",
    "defer_reason",
)
DEFERRED_FORM_JSON_COLUMNS: tuple[str, ...] = (
    "word",
    "pos",
    "senses.id",
    "form",
    "source",
    "tags",
    "table_tags",
    "inflection_template",
    "table_class",
)


@dataclass(frozen=True, slots=True)
class FormDeferralRule:
    """Rule extracting malformed elements from lifted ``forms.*``."""

    table_name: str
    defer_tag: str
    columns: tuple[str, str, str] = (
        "forms.form",
        "forms.source",
        "forms.tags",
    )
    header_tags: frozenset[str] = TABLE_HEADER_TAGS


FORM_DEFERRAL_RULES: SourceRegistry[FormDeferralRule] = SourceRegistry(
    "FORM_DEFERRAL_RULES",
    {
        "kaikki_enwiktionary": FormDeferralRule(
            table_name="forms",
            defer_tag="error-unrecognized-form",
        ),
    },
)


@dataclass(frozen=True, slots=True)
class DictionaryColumnSpec:
    """Rule replacing repeated JSON values with dictionary IDs."""

    column: str
    table_name: str
    key_column: str = "schema_id"
    value_column: str = ""
    element_wise: bool = False
    sort_element_ids: bool = False
    share_with_splits: bool = False
    table_part: str = ""
    implicit_tag: str = ""
    sorted_list: bool = False
    dedup_slot_tags: bool = False

    @property
    def dict_value_column(self) -> str:
        """Return the value column name stored in the dictionary TSV."""
        return self.value_column or self.column


DICTIONARY_COLUMNS: SourceRegistry[tuple[DictionaryColumnSpec, ...]] = (
    SourceRegistry(
        "DICTIONARY_COLUMNS",
        {
            "kaikki_enwiktionary": (
                DictionaryColumnSpec(
                    column="forms.tags",
                    table_name="forms_tags_schemas",
                ),
                DictionaryColumnSpec(
                    column="senses.tags",
                    table_name="records_tags_schemas",
                ),
                DictionaryColumnSpec(
                    column="senses.tags",
                    table_name="inflected_forms_tags_schemas",
                    table_part="inflected_forms",
                    implicit_tag="form-of",
                    sorted_list=True,
                ),
                DictionaryColumnSpec(
                    column="forms.tags",
                    table_name="declinable_forms_forms_tags_schemas",
                    table_part="declinable_forms",
                ),
                DictionaryColumnSpec(
                    column="senses.tags",
                    table_name="declinable_forms_tags_schemas",
                    table_part="declinable_forms",
                    implicit_tag="form-of",
                    sorted_list=True,
                ),
            ),
            "kaikki_plwiktionary": (
                DictionaryColumnSpec(
                    column="forms.tags",
                    table_name="forms_tags_schemas",
                    dedup_slot_tags=True,
                ),
                DictionaryColumnSpec(
                    column="tags",
                    table_name="tags_schemas",
                ),
                DictionaryColumnSpec(
                    column="senses.tags",
                    table_name="senses_tags_schemas",
                ),
                DictionaryColumnSpec(
                    column="senses.topics",
                    table_name="senses_topics_schemas",
                ),
            ),
            "nkjp1m": (
                DictionaryColumnSpec(
                    column="tags",
                    table_name="tags_schemas",
                    key_column="tag_id",
                    value_column="tags",
                ),
            ),
            "obserwatorium_uw": (
                DictionaryColumnSpec(
                    column="tags.label",
                    table_name="tags_labels",
                    key_column="label_id",
                    value_column="label",
                    element_wise=True,
                    sort_element_ids=True,
                    share_with_splits=True,
                ),
            ),
        },
    )
)

# Lifted list groups whose exact duplicate items (across all active
# columns in the group) are deduplicated, keeping first occurrences.
DEDUPLICATED_LISTS: SourceRegistry[dict[str, tuple[str, ...]]] = (
    SourceRegistry(
        "DEDUPLICATED_LISTS",
        {
            "kaikki_enwiktionary": {
                "etymology_templates": (
                    "etymology_templates.name",
                    "etymology_templates.args.1",
                    "etymology_templates.args.2",
                    "etymology_templates.args.3",
                ),
                "etymology_links": ("etymology_links",),
                "senses.categories": ("senses.categories.name",),
            },
            "kaikki_plwiktionary": {
                "etymology_links": ("etymology_links",),
                "forms": ("forms.form", "forms.tags", "forms.sense_index"),
                "related": (
                    "related.word",
                    "related.sense_index",
                    "related.tags",
                ),
            },
        },
    )
)


@dataclass(frozen=True, slots=True)
class TemplateFilterRule:
    """Rule dropping auxiliary templates from synchronized columns."""

    group: str
    name_column: str
    columns: tuple[str, ...]
    excluded_names: frozenset[str]


HELPER_ETYMOLOGY_TEMPLATES = frozenset(
    {
        "etydate",
        "glossary",
        "lg",
        "lit",
        "m-g",
        "mdash",
        "nonlemma",
        "ref",
        "yesno",
    }
)
TEMPLATE_FILTERS: SourceRegistry[tuple[TemplateFilterRule, ...]] = (
    SourceRegistry(
        "TEMPLATE_FILTERS",
        {
            "kaikki_enwiktionary": (
                TemplateFilterRule(
                    group="etymology_templates",
                    name_column="etymology_templates.name",
                    columns=(
                        "etymology_templates.name",
                        "etymology_templates.args.1",
                        "etymology_templates.args.2",
                        "etymology_templates.args.3",
                    ),
                    excluded_names=HELPER_ETYMOLOGY_TEMPLATES,
                ),
            ),
        },
    )
)


def template_filters_for(
    source: str, columns: Sequence[str]
) -> tuple[TemplateFilterRule, ...]:
    """Return configured template filters whose columns exist."""
    configured = TEMPLATE_FILTERS.get(source, ())
    if not configured:
        return ()
    present = set(columns)
    result: list[TemplateFilterRule] = []
    for rule in configured:
        if rule.name_column not in present:
            continue
        active_cols = tuple(c for c in rule.columns if c in present)
        if active_cols:
            result.append(
                TemplateFilterRule(
                    rule.group,
                    rule.name_column,
                    active_cols,
                    rule.excluded_names,
                )
            )
    return tuple(result)


def filter_template_group(
    row: Mapping[str, str], rule: TemplateFilterRule
) -> tuple[dict[str, str], int]:
    """Drop excluded template entries across synchronized columns."""
    name_cell = row.get(rule.name_column, "")
    if not name_cell:
        return dict(row), 0
    names = json.loads(name_cell)
    if not isinstance(names, list):
        msg = f"Expected JSON list in {rule.name_column!r}"
        raise TypeError(msg)
    kept = [
        idx
        for idx, name in enumerate(names)
        if not (isinstance(name, str) and name in rule.excluded_names)
    ]
    removed = len(names) - len(kept)
    if not removed:
        return dict(row), 0
    updated = dict(row)
    if not kept:
        for col in rule.columns:
            updated[col] = ""
        return updated, removed
    for col in rule.columns:
        cell = row.get(col, "")
        if not cell:
            continue
        items = json.loads(cell)
        updated[col] = json_text([items[i] for i in kept])
    return updated, removed


@dataclass(frozen=True, slots=True)
class CompanionTableSpec:
    """Rule splitting selected columns into a companion TSV."""

    table_name: str
    column_suffix: str = ""
    columns: tuple[str, ...] = ()
    table_part: str = ""
    key_column: str = "record_row"
    context_columns: tuple[str, ...] = ()
    default_value: str = ""
    always_record: bool = False
    long_field_column: str = ""
    long_format_column: str = ""


COMPANION_TABLES: SourceRegistry[tuple[CompanionTableSpec, ...]] = (
    SourceRegistry(
        "COMPANION_TABLES",
        {
            "kaikki_enwiktionary": (
                CompanionTableSpec(
                    table_name="records_categories",
                    columns=("senses.categories.name",),
                    key_column="record_row",
                    default_value="[]",
                    always_record=True,
                    long_format_column="category",
                ),
                CompanionTableSpec(
                    table_name="inflected_forms_categories",
                    columns=("senses.categories.name",),
                    table_part="inflected_forms",
                    key_column="inflected_row",
                    default_value="[]",
                    always_record=True,
                    long_format_column="category",
                ),
                CompanionTableSpec(
                    table_name="declinable_forms_categories",
                    columns=("senses.categories.name",),
                    table_part="declinable_forms",
                    key_column="record_row",
                    default_value="[]",
                    always_record=True,
                    long_format_column="category",
                ),
            ),
            "kaikki_plwiktionary": (
                CompanionTableSpec(
                    table_name="records_categories",
                    columns=("senses.categories.name",),
                    key_column="record_row",
                    default_value="",
                    always_record=True,
                    long_format_column="category",
                ),
            ),
            "obserwatorium_uw": (
                CompanionTableSpec(
                    table_name="html_fields",
                    column_suffix=".html",
                    long_field_column="field",
                    long_format_column="html",
                ),
                CompanionTableSpec(
                    table_name="redirects_html_fields",
                    column_suffix=".html",
                    table_part="redirects",
                    long_field_column="field",
                    long_format_column="html",
                ),
            ),
        },
    )
)


def companion_tables_for(
    source: str, columns: Sequence[str]
) -> tuple[tuple[CompanionTableSpec, tuple[str, ...]], ...]:
    """Return companion-table specs and their matched ``columns``."""
    configured = COMPANION_TABLES.get(source, ())
    if not configured:
        return ()
    present = set(columns)
    result: list[tuple[CompanionTableSpec, tuple[str, ...]]] = []
    for spec in configured:
        if spec.columns:
            matched = tuple(c for c in spec.columns if c in present)
        elif spec.column_suffix:
            matched = tuple(
                c for c in columns if c.endswith(spec.column_suffix)
            )
        else:
            matched = ()
        if matched and (
            spec.key_column in ROW_KEY_COLUMNS or spec.key_column in present
        ):
            result.append((spec, matched))
    return tuple(result)


def _iter_companion_file(
    path: Path, key_col: str, val_cols: tuple[str, ...]
) -> Iterator[tuple[int, dict[str, str]]]:
    """Stream ``(record_row, values)`` pairs from a companion TSV."""
    names = [key_col, *val_cols]
    for batch in read_tsv_batches_arrow(path, names):
        keys = cast("list[str]", batch.column(key_col).to_pylist())
        cols = [
            cast("list[str]", batch.column(col).to_pylist())
            for col in val_cols
        ]
        for idx, key in enumerate(keys):
            yield (
                int(key),
                {col: cols[c_i][idx] for c_i, col in enumerate(val_cols)},
            )


def _iter_long_companion_file(
    path: Path, key_col: str, long_col: str, val_col: str
) -> Iterator[tuple[int, dict[str, str]]]:
    """Stream grouped ``(row_num, {val_col: json_list})`` entries."""
    current_row: int | None = None
    items: list[object] = []
    for batch in read_tsv_batches_arrow(path, [key_col, long_col]):
        keys = cast("list[str]", batch.column(key_col).to_pylist())
        vals = cast("list[str]", batch.column(long_col).to_pylist())
        for key_s, val_s in zip(keys, vals, strict=True):
            row_num = int(key_s)
            if current_row is not None and row_num != current_row:
                yield current_row, {val_col: json_text(items)}
                items = []
            current_row = row_num
            items.append(json.loads(val_s))
    if current_row is not None:
        yield current_row, {val_col: json_text(items)}


def _iter_long_field_companion_file(
    path: Path, key_col: str, field_col: str, val_col: str
) -> Iterator[tuple[int, dict[str, str]]]:
    """Stream grouped ``(row_num, {field_name: raw_val})`` entries."""
    current_row: int | None = None
    mapping: dict[str, str] = {}
    for batch in read_tsv_batches_arrow(path, [key_col, field_col, val_col]):
        keys = cast("list[str]", batch.column(key_col).to_pylist())
        fields = cast("list[str]", batch.column(field_col).to_pylist())
        vals = cast("list[str]", batch.column(val_col).to_pylist())
        for key_s, field_s, val_s in zip(keys, fields, vals, strict=True):
            row_num = int(key_s)
            if current_row is not None and row_num != current_row:
                yield current_row, mapping
                mapping = {}
            current_row = row_num
            mapping[field_s] = val_s
    if current_row is not None:
        yield current_row, mapping


def _load_keyed_companion(
    path: Path,
    key_col: str,
    val_cols: tuple[str, ...],
    key_meta: Mapping[str, Any] | None = None,
) -> dict[str, dict[str, str]]:
    """Load a sparse key-indexed companion TSV into a lookup dict."""
    names = [*key_read_columns(key_col, key_meta), *val_cols]
    lookup: dict[str, dict[str, str]] = {}
    for batch in read_tsv_batches_arrow(path, names):
        keys = key_values_from_batch(batch, key_col, key_meta)
        cols = [
            cast("list[str]", batch.column(col).to_pylist())
            for col in val_cols
        ]
        for idx, key in enumerate(keys):
            lookup[key] = {
                col: cols[c_i][idx] for c_i, col in enumerate(val_cols)
            }
    return lookup


class CompanionMerger:
    """Join row-streamed or key-indexed companion TSVs onto rows."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Open streaming iterators and load keyed companion tables."""
        self._streams: list[
            tuple[
                tuple[str, ...],
                str,
                Iterator[tuple[int, dict[str, str]]],
                tuple[int, dict[str, str]] | None,
            ]
        ] = []
        self._keyed: list[
            tuple[str, tuple[str, ...], str, dict[str, dict[str, str]]]
        ] = []
        raw_tables: Mapping[str, Mapping[str, Any]] = summary.get(
            COMPANION_TABLES_KEY, {}
        )
        if not raw_tables:
            return
        table_rel = str(summary["path"])
        for meta in raw_tables.values():
            key_col = str(meta["key_column"])
            val_cols = tuple(str(c) for c in meta["value_columns"])
            default_val = str(meta.get("default_value", ""))
            rel_path = meta.get("path")
            if key_col in ROW_KEY_COLUMNS:
                if rel_path:
                    comp_path = resolve_dictionary_path(
                        table_path, table_rel, str(rel_path)
                    )
                    long_col = str(meta.get("long_format_column", ""))
                    field_col = str(meta.get("long_field_column", ""))
                    if long_col and field_col:
                        stream = _iter_long_field_companion_file(
                            comp_path, key_col, field_col, long_col
                        )
                    elif long_col and len(val_cols) == 1:
                        stream = _iter_long_companion_file(
                            comp_path, key_col, long_col, val_cols[0]
                        )
                    else:
                        stream = _iter_companion_file(
                            comp_path, key_col, val_cols
                        )
                    head = next(stream, None)
                else:
                    stream = iter(())
                    head = None
                self._streams.append((val_cols, default_val, stream, head))
            else:
                lookup: dict[str, dict[str, str]] = {}
                if rel_path:
                    comp_path = resolve_dictionary_path(
                        table_path, table_rel, str(rel_path)
                    )
                    key_meta = cast(
                        "Mapping[str, Any] | None",
                        meta.get(SPLIT_ID_COLUMNS_KEY, {}).get(key_col),
                    )
                    lookup = _load_keyed_companion(
                        comp_path, key_col, val_cols, key_meta
                    )
                self._keyed.append((key_col, val_cols, default_val, lookup))

    @property
    def active(self) -> bool:
        """Return whether at least one companion table is attached."""
        return bool(self._streams or self._keyed)

    def merge_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Inject companion column values for 1-based ``row_num``."""
        for idx, (val_cols, default_val, stream, head) in enumerate(
            self._streams
        ):
            if head is not None and head[0] == row_num:
                cells.update(head[1])
                for col in val_cols:
                    cells.setdefault(col, default_val)
                self._streams[idx] = (
                    val_cols,
                    default_val,
                    stream,
                    next(stream, None),
                )
            else:
                for col in val_cols:
                    cells.setdefault(col, default_val)
        for key_col, val_cols, default_val, lookup in self._keyed:
            key = cells.get(key_col, "")
            matched = lookup.get(key)
            if matched is not None:
                cells.update(matched)
            else:
                for col in val_cols:
                    cells.setdefault(col, default_val)


def deduplicated_lists_for(
    source: str, columns: Sequence[str]
) -> dict[str, tuple[str, ...]]:
    """Return deduplication column groups present in ``columns``."""
    configured = DEDUPLICATED_LISTS.get(source, {})
    if not configured:
        return {}
    present = set(columns)
    result: dict[str, tuple[str, ...]] = {}
    for group, cols in configured.items():
        active = tuple(col for col in cols if col in present)
        if active:
            result[group] = active
    return result


def deduplicate_list_group(
    row: Mapping[str, str], columns: Sequence[str]
) -> tuple[dict[str, str], int]:
    """Deduplicate synchronized lifted-list ``columns`` in order."""
    if not columns or not any(row.get(col, "") for col in columns):
        return dict(row), 0
    lists = [json.loads(row[col]) for col in columns]
    if not all(isinstance(items, list) for items in lists):
        msg = f"Expected JSON lists for deduplication in {columns!r}"
        raise TypeError(msg)
    length = len(lists[0])
    if any(len(items) != length for items in lists[1:]):
        msg = f"Unsynchronized list lengths across {columns!r}"
        raise ValueError(msg)
    seen: set[str] = set()
    kept: list[int] = []
    for idx in range(length):
        key = json_text([items[idx] for items in lists])
        if key not in seen:
            seen.add(key)
            kept.append(idx)
    removed = length - len(kept)
    if not removed:
        return dict(row), 0
    updated = dict(row)
    for col, items in zip(columns, lists, strict=True):
        updated[col] = json_text([items[i] for i in kept])
    return updated, removed


def deduplicate_row_lists(
    row: Mapping[str, str],
    groups: Mapping[str, Sequence[str]],
) -> tuple[dict[str, str], dict[str, int]]:
    """Deduplicate all configured lifted-list groups in ``row``."""
    if not groups:
        return dict(row), {}
    updated = dict(row)
    removed_by_group: dict[str, int] = {}
    for group, cols in groups.items():
        updated, removed = deduplicate_list_group(updated, cols)
        if removed:
            removed_by_group[group] = removed
    return updated, removed_by_group


def dictionary_columns_for(
    source: str, columns: Sequence[str]
) -> tuple[DictionaryColumnSpec, ...]:
    """Return dictionary-encoded column specs present in ``columns``."""
    configured = DICTIONARY_COLUMNS.get(source, ())
    if not configured:
        return ()
    present = set(columns)
    return tuple(spec for spec in configured if spec.column in present)


def resolve_dictionary_path(
    table_path: Path, table_rel_path: str, dict_rel_path: str
) -> Path:
    """Resolve a dictionary TSV path relative to the Stage 00b root."""
    depth = len(Path(table_rel_path).parts)
    stage_root = table_path.parents[depth - 1]
    return stage_root / dict_rel_path


@dataclass(frozen=True, slots=True)
class LoadedDictionary:
    """Loaded lookup dictionary and reconstruction options."""

    lookup: dict[str, str]
    element_wise: bool = False
    implicit_tag: str = ""
    sorted_list: bool = False


def deduplicate_slot_tags(cell: str) -> tuple[str, int]:
    """Deduplicate tags inside each JSON list slot keeping order."""
    items = json.loads(cell)
    if not isinstance(items, list):
        return cell, 0
    removed = 0
    cleaned: list[object] = []
    for slot in items:
        if isinstance(slot, list):
            deduped = list(dict.fromkeys(slot))
            removed += len(slot) - len(deduped)
            cleaned.append(deduped)
        else:
            cleaned.append(slot)
    if not removed:
        return cell, 0
    return json_text(cleaned), removed


def strip_implicit_tag(
    cell: str, implicit_tag: str, *, sorted_list: bool
) -> str:
    """Strip ``implicit_tag`` from JSON list ``cell`` after checks."""
    items = json.loads(cell)
    if not isinstance(items, list):
        msg = f"Expected JSON list for implicit_tag={implicit_tag!r}"
        raise TypeError(msg)
    if items.count(implicit_tag) != 1:
        msg = f"Expected exactly one {implicit_tag!r} in {items!r}"
        raise ValueError(msg)
    if sorted_list and items != sorted(items):
        msg = f"Expected sorted tag list for implicit_tag: {items!r}"
        raise ValueError(msg)
    return json_text([tag for tag in items if tag != implicit_tag])


def load_column_dictionaries(
    table_path: Path, summary: Mapping[str, Any]
) -> dict[str, LoadedDictionary]:
    """Load all dictionary lookup tables referenced by ``summary``."""
    raw_dicts: Mapping[str, Mapping[str, Any]] = summary.get(
        DICTIONARY_COLUMNS_KEY, {}
    )
    if not raw_dicts:
        return {}
    table_rel = str(summary["path"])
    loaded: dict[str, LoadedDictionary] = {}
    for column, meta in raw_dicts.items():
        dict_path = resolve_dictionary_path(
            table_path, table_rel, str(meta["path"])
        )
        key_col = str(meta["key_column"])
        val_col = str(meta["value_column"])
        lookup: dict[str, str] = {}
        for batch in read_tsv_batches_arrow(dict_path, [key_col, val_col]):
            keys = cast("list[str]", batch.column(key_col).to_pylist())
            vals = cast("list[str]", batch.column(val_col).to_pylist())
            lookup.update(zip(keys, vals, strict=True))
        loaded[column] = LoadedDictionary(
            lookup=lookup,
            element_wise=bool(meta.get("element_wise", False)),
            implicit_tag=str(meta.get("implicit_tag", "")),
            sorted_list=bool(meta.get("sorted", False)),
        )
    return loaded


def expand_dictionary_cells(
    cells: Mapping[str, str],
    dictionaries: Mapping[str, LoadedDictionary],
) -> dict[str, str]:
    """Replace dictionary IDs in ``cells`` with full JSON values."""
    if not dictionaries:
        return dict(cells)
    updated = dict(cells)
    for column, loaded in dictionaries.items():
        raw_val = updated.get(column, "")
        if not raw_val:
            continue
        if loaded.element_wise:
            ids = json.loads(raw_val)
            restored: list[object] = []
            for item_id in ids:
                key = str(item_id)
                if key not in loaded.lookup:
                    msg = f"Unknown dictionary id {key!r} for {column!r}"
                    raise KeyError(msg)
                restored.append(json.loads(loaded.lookup[key]))
            updated[column] = json_text(restored)
            continue
        if raw_val not in loaded.lookup:
            msg = f"Unknown dictionary id {raw_val!r} for {column!r}"
            raise KeyError(msg)
        val = loaded.lookup[raw_val]
        if loaded.implicit_tag:
            items = cast("list[str]", json.loads(val))
            items.append(loaded.implicit_tag)
            if loaded.sorted_list:
                items.sort()
            val = json_text(items)
        updated[column] = val
    return updated


@dataclass(frozen=True, slots=True)
class DeferredFormRow:
    """One malformed or orphaned form item moved to deferred forms."""

    form_index: int
    form: object
    source: object
    tags: object
    table_tags: str | None
    inflection_template: str | None
    table_class: str | None
    reason: str

    def to_cells(
        self, record_row: int, row: Mapping[str, str]
    ) -> tuple[str, ...]:
        """Format this deferred item as a TSV row tuple."""
        return (
            str(record_row),
            row.get("word", ""),
            row.get("pos", ""),
            row.get("senses.id", ""),
            str(self.form_index),
            json_text(self.form),
            json_text(self.source),
            json_text(self.tags),
            json_text(self.table_tags) if self.table_tags is not None else "",
            (
                json_text(self.inflection_template)
                if self.inflection_template is not None
                else ""
            ),
            (
                json_text(self.table_class)
                if self.table_class is not None
                else ""
            ),
            self.reason,
        )


@dataclass(slots=True)
class _SectionState:
    """Header context for one inflection table within ``forms.*``."""

    table_tags: str | None = None
    inflection_template: str | None = None
    table_class: str | None = None
    header_indices: list[int] = field(default_factory=list)
    kept_forms: int = 0
    deferred_forms: int = 0


def form_deferral_rule_for(
    source: str, columns: Sequence[str]
) -> FormDeferralRule | None:
    """Return the form-deferral rule for ``source`` if columns exist."""
    rule = FORM_DEFERRAL_RULES.get(source)
    if rule is None:
        return None
    present = set(columns)
    if not set(rule.columns) <= present:
        return None
    return rule


def _flush_section(
    section: _SectionState,
    lists: tuple[list[object], list[object], list[object]],
    kept_set: set[int],
    deferred: list[DeferredFormRow],
) -> None:
    """Move orphaned section headers to ``deferred``."""
    if not section.header_indices:
        return
    forms, sources, tags_list = lists
    if section.kept_forms == 0 and section.deferred_forms > 0:
        for idx in section.header_indices:
            kept_set.discard(idx)
            deferred.append(
                DeferredFormRow(
                    form_index=idx,
                    form=forms[idx],
                    source=sources[idx],
                    tags=tags_list[idx],
                    table_tags=section.table_tags,
                    inflection_template=section.inflection_template,
                    table_class=section.table_class,
                    reason=ORPHANED_HEADER_REASON,
                )
            )


def _apply_header_item(
    section: _SectionState,
    idx: int,
    form_val: object,
    item_tags: set[str],
) -> None:
    """Update ``section`` fields from a table-header item."""
    text = str(form_val) if form_val is not None else None
    if "table-tags" in item_tags:
        section.table_tags = text
    elif "inflection-template" in item_tags:
        section.inflection_template = text
    elif "class" in item_tags:
        section.table_class = text
    section.header_indices.append(idx)


def _starts_new_section(section: _SectionState, item_tags: set[str]) -> bool:
    """Tell whether a header item begins a new inflection table."""
    if "table-tags" in item_tags:
        return True
    if "inflection-template" in item_tags:
        return (
            section.inflection_template is not None
            or section.kept_forms > 0
            or section.deferred_forms > 0
        )
    return False


def _load_form_lists(
    row: Mapping[str, str], columns: tuple[str, str, str]
) -> tuple[list[object], list[object], list[object]] | None:
    """Decode synchronized ``forms.{form,source,tags}`` lists."""
    form_col, source_col, tags_col = columns
    tags_cell = row.get(tags_col, "")
    if not tags_cell:
        return None
    forms = json.loads(row[form_col])
    sources = json.loads(row[source_col])
    tags_list = json.loads(tags_cell)
    if not (
        isinstance(forms, list)
        and isinstance(sources, list)
        and isinstance(tags_list, list)
    ):
        msg = "Expected JSON lists in forms.{form,source,tags}"
        raise TypeError(msg)
    if not (len(forms) == len(sources) == len(tags_list)):
        msg = "Unsynchronized lengths across forms.{form,source,tags}"
        raise ValueError(msg)
    return forms, sources, tags_list


def split_deferred_forms(
    row: Mapping[str, str], rule: FormDeferralRule
) -> tuple[dict[str, str], tuple[DeferredFormRow, ...]]:
    """Split malformed form items out of ``row`` keeping table headers.

    Active ``forms.{form,source,tags}`` remain synchronized and keep
    table headers whenever at least one valid form stays in that table.
    Headers whose forms were all deferred move with
    ``ORPHANED_HEADER_REASON``.
    """
    loaded = _load_form_lists(row, rule.columns)
    if loaded is None:
        return dict(row), ()
    forms, sources, tags_list = loaded
    if not any(
        isinstance(tags, list) and rule.defer_tag in tags for tags in tags_list
    ):
        return dict(row), ()

    kept_set: set[int] = set()
    deferred: list[DeferredFormRow] = []
    section = _SectionState()

    for idx, (fm, src, tags) in enumerate(
        zip(forms, sources, tags_list, strict=True)
    ):
        item_tags = (
            {str(tag) for tag in tags} if isinstance(tags, list) else set()
        )
        if rule.header_tags & item_tags:
            if _starts_new_section(section, item_tags):
                _flush_section(section, loaded, kept_set, deferred)
                section = _SectionState()
            _apply_header_item(section, idx, fm, item_tags)
            kept_set.add(idx)
            continue
        if rule.defer_tag in item_tags:
            section.deferred_forms += 1
            deferred.append(
                DeferredFormRow(
                    form_index=idx,
                    form=fm,
                    source=src,
                    tags=tags,
                    table_tags=section.table_tags,
                    inflection_template=section.inflection_template,
                    table_class=section.table_class,
                    reason=ERROR_FORM_REASON,
                )
            )
            continue
        section.kept_forms += 1
        kept_set.add(idx)

    _flush_section(section, loaded, kept_set, deferred)
    deferred.sort(key=lambda item: item.form_index)
    kept_indices = sorted(kept_set)

    updated = dict(row)
    form_col, source_col, tags_col = rule.columns
    if kept_indices:
        updated[form_col] = json_text([forms[i] for i in kept_indices])
        updated[source_col] = json_text([sources[i] for i in kept_indices])
        updated[tags_col] = json_text([tags_list[i] for i in kept_indices])
    else:
        updated[form_col] = ""
        updated[source_col] = ""
        updated[tags_col] = ""
    return updated, tuple(deferred)


def merge_deferred_forms(
    active_forms: Sequence[object],
    active_sources: Sequence[object],
    active_tags: Sequence[object],
    deferred_rows: Sequence[DeferredFormRow],
) -> tuple[list[object], list[object], list[object]]:
    """Rebuild original ``forms.*`` lists from active and deferred."""
    total = len(active_forms) + len(deferred_rows)
    by_index = {item.form_index: item for item in deferred_rows}
    forms: list[object] = []
    sources: list[object] = []
    tags: list[object] = []
    active_iter = iter(
        zip(active_forms, active_sources, active_tags, strict=True)
    )
    for idx in range(total):
        item = by_index.get(idx)
        if item is not None:
            forms.append(item.form)
            sources.append(item.source)
            tags.append(item.tags)
        else:
            fm, src, tgs = next(active_iter)
            forms.append(fm)
            sources.append(src)
            tags.append(tgs)
    return forms, sources, tags


@dataclass(frozen=True, slots=True)
class FormsSourceRule:
    """Rule deriving ``forms.source`` from tags, template and pos."""

    exceptions_table: str = FORMS_SOURCE_EXCEPTION_TABLE
    source_column: str = "forms.source"
    tags_column: str = "forms.tags"
    template_column: str = "inflection_templates.name"
    pos_column: str = "pos"
    null_if_contains: str = "alternative"
    null_if_subset: frozenset[str] = FORMS_SOURCE_NULL_TAGS
    declension_value: str = "declension"
    conjugation_value: str = "conjugation"


DERIVED_FORMS_SOURCE_RULES: SourceRegistry[FormsSourceRule] = SourceRegistry(
    "DERIVED_FORMS_SOURCE_RULES",
    {
        "kaikki_enwiktionary": FormsSourceRule(),
    },
)


def forms_source_rule_for(
    source: str, columns: Sequence[str]
) -> FormsSourceRule | None:
    """Return the derived ``forms.source`` rule if columns exist."""
    rule = DERIVED_FORMS_SOURCE_RULES.get(source)
    if rule is None:
        return None
    required = {
        rule.source_column,
        rule.tags_column,
        rule.pos_column,
    }
    if not required <= set(columns):
        return None
    return rule


def predict_forms_source(
    tags_list: Sequence[object],
    inflection_name: str,
    pos: str,
    rule: FormsSourceRule | None = None,
) -> list[str | None]:
    """Predict ``forms.source`` values for one row's ``forms.tags``."""
    cfg = rule if rule is not None else FormsSourceRule()
    default_src = (
        cfg.declension_value
        if (inflection_name or pos != "verb")
        else cfg.conjugation_value
    )
    predicted: list[str | None] = []
    for tags in tags_list:
        tag_set = (
            {str(t) for t in tags} if isinstance(tags, list) else set[str]()
        )
        if cfg.null_if_contains in tag_set or tag_set <= cfg.null_if_subset:
            predicted.append(None)
        else:
            predicted.append(default_src)
    return predicted


def _decode_forms_source_list(cell: str, expected_len: int) -> list[object]:
    """Decode raw or uniform-collapsed ``forms.source`` as a list."""
    if not cell:
        return [None] * expected_len
    parsed = json.loads(cell)
    if isinstance(parsed, list):
        if len(parsed) != expected_len:
            msg = (
                f"Expected {expected_len} items in forms.source, "
                f"got {len(parsed)}"
            )
            raise ValueError(msg)
        return parsed
    return [parsed] * expected_len


def _decode_str_cell(cell: str) -> str:
    """Decode a JSON string cell (or singleton string list) to str."""
    if not cell:
        return ""
    parsed = json.loads(cell)
    if isinstance(parsed, str):
        return parsed
    if (
        isinstance(parsed, list)
        and len(parsed) == 1
        and isinstance(parsed[0], str)
    ):
        return parsed[0]
    return ""


def extract_forms_source_exception(
    row: Mapping[str, str], rule: FormsSourceRule
) -> tuple[str | None, bool]:
    """Validate ``forms.source`` rule and return exception cell."""
    tags_cell = row.get(rule.tags_column, "")
    if not tags_cell:
        return None, False
    tags_list = cast("list[object]", json.loads(tags_cell))
    actual = _decode_forms_source_list(
        row.get(rule.source_column, ""), len(tags_list)
    )
    predicted = predict_forms_source(
        tags_list,
        _decode_str_cell(row.get(rule.template_column, "")),
        _decode_str_cell(row.get(rule.pos_column, "")),
        rule,
    )
    if actual == predicted:
        return None, True
    return collapse_uniform_cell(json_text(actual)), False


def derived_forms_source_summary(
    rule: FormsSourceRule,
    matched_rows: int,
    exceptions_entry: dict[str, Any] | None,
) -> dict[str, Any]:
    """Build ``derived_forms_source`` metadata dictionary."""
    entry: dict[str, Any] = {
        "column": rule.source_column,
        "tags_column": rule.tags_column,
        "template_column": rule.template_column,
        "pos_column": rule.pos_column,
        "null_if_contains": rule.null_if_contains,
        "null_if_subset": sorted(rule.null_if_subset),
        "declension_value": rule.declension_value,
        "conjugation_value": rule.conjugation_value,
        "matched_rows": matched_rows,
    }
    if exceptions_entry is not None:
        entry["exceptions_file"] = exceptions_entry
    return entry


def _iter_forms_source_exceptions(
    path: Path, source_col: str
) -> Iterator[tuple[int, str]]:
    """Stream ``(record_row, forms.source)`` exception pairs."""
    for batch in read_tsv_batches_arrow(path, ["record_row", source_col]):
        rows = cast("list[str]", batch.column("record_row").to_pylist())
        vals = cast("list[str]", batch.column(source_col).to_pylist())
        for row_s, val_s in zip(rows, vals, strict=True):
            yield int(row_s), val_s


class FormsSourceRestorer:
    """Restore computable ``forms.source`` lists in Stage 00c."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Load optional ``forms_source_exceptions`` stream and rule."""
        meta: Mapping[str, Any] | None = summary.get(DERIVED_FORMS_SOURCE_KEY)
        self._active = meta is not None
        self._stream: Iterator[tuple[int, str]] | None = None
        self._head: tuple[int, str] | None = None
        self._rule = FormsSourceRule()
        if meta is None:
            return
        self._rule = FormsSourceRule(
            source_column=str(meta.get("column", "forms.source")),
            tags_column=str(meta.get("tags_column", "forms.tags")),
            template_column=str(
                meta.get("template_column", "inflection_templates.name")
            ),
            pos_column=str(meta.get("pos_column", "pos")),
            null_if_contains=str(meta.get("null_if_contains", "alternative")),
            null_if_subset=frozenset(
                str(t)
                for t in meta.get("null_if_subset", FORMS_SOURCE_NULL_TAGS)
            ),
            declension_value=str(meta.get("declension_value", "declension")),
            conjugation_value=str(
                meta.get("conjugation_value", "conjugation")
            ),
        )
        exc_meta: Mapping[str, Any] | None = meta.get("exceptions_file")
        if exc_meta and exc_meta.get("path"):
            exc_path = resolve_dictionary_path(
                table_path, str(summary["path"]), str(exc_meta["path"])
            )
            self._stream = _iter_forms_source_exceptions(
                exc_path, self._rule.source_column
            )
            self._head = next(self._stream, None)

    @property
    def active(self) -> bool:
        """Return whether ``forms.source`` restoration applies."""
        return self._active

    def restore_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Reconstruct ``forms.source`` for 1-based ``row_num``."""
        if not self._active:
            return
        exc_cell: str | None = None
        if self._head is not None and self._head[0] == row_num:
            _, exc_cell = self._head
            self._head = (
                next(self._stream, None) if self._stream is not None else None
            )
        rule = self._rule
        tags_cell = cells.get(rule.tags_column, "")
        if not tags_cell:
            cells[rule.source_column] = exc_cell or ""
            return
        tags_list = cast("list[object]", json.loads(tags_cell))
        if exc_cell is not None:
            expanded = _decode_forms_source_list(exc_cell, len(tags_list))
            cells[rule.source_column] = json_text(expanded)
            return
        predicted = predict_forms_source(
            tags_list,
            _decode_str_cell(cells.get(rule.template_column, "")),
            _decode_str_cell(cells.get(rule.pos_column, "")),
            rule,
        )
        cells[rule.source_column] = json_text(predicted)


@dataclass(frozen=True, slots=True)
class FormsSenseIndexRule:
    """Derive ``forms.sense_index`` from ``senses.sense_index``."""

    exceptions_table: str = FORMS_SENSE_INDEX_EXCEPTION_TABLE
    target_column: str = "forms.sense_index"
    source_column: str = "senses.sense_index"
    forms_column: str = "forms.form"


DERIVED_FORMS_SENSE_INDEX_RULES: SourceRegistry[FormsSenseIndexRule] = (
    SourceRegistry(
        "DERIVED_FORMS_SENSE_INDEX_RULES",
        {
            "kaikki_plwiktionary": FormsSenseIndexRule(),
        },
    )
)


def forms_sense_index_rule_for(
    source: str, columns: Sequence[str]
) -> FormsSenseIndexRule | None:
    """Return the derived ``forms.sense_index`` rule if present."""
    rule = DERIVED_FORMS_SENSE_INDEX_RULES.get(source)
    if rule is None:
        return None
    required = {rule.target_column, rule.source_column, rule.forms_column}
    if not required <= set(columns):
        return None
    return rule


def extract_forms_sense_index_exception(
    row: Mapping[str, str], rule: FormsSenseIndexRule
) -> tuple[str | None, bool]:
    """Validate ``forms.sense_index`` rule and return exception cell."""
    if not row.get(rule.forms_column, ""):
        return None, False
    target_cell = row.get(rule.target_column, "")
    source_cell = row.get(rule.source_column, "")
    if target_cell == "null":
        target_cell = ""
    if target_cell and target_cell == source_cell:
        return None, True
    if not target_cell:
        return "", False
    return collapse_uniform_cell(target_cell), False


def derived_forms_sense_index_summary(
    rule: FormsSenseIndexRule,
    matched_rows: int,
    exceptions_entry: dict[str, Any] | None,
) -> dict[str, Any]:
    """Build ``derived_forms_sense_index`` metadata dictionary."""
    entry: dict[str, Any] = {
        "column": rule.target_column,
        "source_column": rule.source_column,
        "forms_column": rule.forms_column,
        "matched_rows": matched_rows,
    }
    if exceptions_entry is not None:
        entry["exceptions_file"] = exceptions_entry
    return entry


class FormsSenseIndexRestorer:
    """Restore derived ``forms.sense_index`` lists in Stage 00c."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Load optional ``forms_sense_index_exceptions`` stream."""
        meta: Mapping[str, Any] | None = summary.get(
            DERIVED_FORMS_SENSE_INDEX_KEY
        )
        self._active = meta is not None
        self._stream: Iterator[tuple[int, str]] | None = None
        self._head: tuple[int, str] | None = None
        self._rule = FormsSenseIndexRule()
        if meta is None:
            return
        self._rule = FormsSenseIndexRule(
            target_column=str(meta.get("column", "forms.sense_index")),
            source_column=str(meta.get("source_column", "senses.sense_index")),
            forms_column=str(meta.get("forms_column", "forms.form")),
        )
        exc_meta: Mapping[str, Any] | None = meta.get("exceptions_file")
        if exc_meta and exc_meta.get("path"):
            exc_path = resolve_dictionary_path(
                table_path, str(summary["path"]), str(exc_meta["path"])
            )
            self._stream = _iter_forms_source_exceptions(
                exc_path, self._rule.target_column
            )
            self._head = next(self._stream, None)

    @property
    def active(self) -> bool:
        """Return whether ``forms.sense_index`` restoration applies."""
        return self._active

    def restore_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Reconstruct ``forms.sense_index`` for 1-based ``row_num``."""
        if not self._active:
            return
        exc_cell: str | None = None
        if self._head is not None and self._head[0] == row_num:
            _, exc_cell = self._head
            self._head = (
                next(self._stream, None) if self._stream is not None else None
            )
        rule = self._rule
        forms_cell = cells.get(rule.forms_column, "")
        if not forms_cell:
            cells[rule.target_column] = ""
            return
        length = len(cast("list[object]", json.loads(forms_cell)))
        if exc_cell is not None:
            if not exc_cell or exc_cell == "null":
                cells[rule.target_column] = ""
                return
            expanded = _decode_forms_source_list(exc_cell, length)
            cells[rule.target_column] = json_text(expanded)
            return
        default_val = _decode_str_cell(cells.get(rule.source_column, ""))
        if not default_val:
            cells[rule.target_column] = ""
            return
        cells[rule.target_column] = json_text([default_val] * length)
