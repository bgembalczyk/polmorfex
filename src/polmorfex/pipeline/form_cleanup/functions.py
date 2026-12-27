"""Stage 00b cleanup helpers for lifted ``forms.*`` columns.

This module isolates malformed inflection-form items (such as
``error-unrecognized-form`` rows produced by ``pl-adecl``) into a
separate deferred TSV table while keeping synchronized active form
lists and preserving inflection-table header context.
"""

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import json_text, read_tsv_batches_arrow, str_column
from polmorfex.pipeline.form_cleanup.constants import (
    DICTIONARY_COLUMNS_KEY,
    ERROR_FORM_REASON,
    ORPHANED_HEADER_REASON,
    ROW_KEY_COLUMNS,
)
from polmorfex.pipeline.form_cleanup.deferred_form_row import DeferredFormRow
from polmorfex.pipeline.form_cleanup.forms_source_rule import FormsSourceRule
from polmorfex.pipeline.form_cleanup.loaded_dictionary import LoadedDictionary
from polmorfex.pipeline.form_cleanup.registries import (
    COMPANION_TABLES,
    DEDUPLICATED_LISTS,
    DERIVED_FORMS_SENSE_INDEX_RULES,
    DERIVED_FORMS_SOURCE_RULES,
    DICTIONARY_COLUMNS,
    FORM_DEFERRAL_RULES,
    TEMPLATE_FILTERS,
)
from polmorfex.pipeline.form_cleanup.result_types import (
    CompanionTableMatch,
    DeduplicatedListGroup,
    DeduplicatedRowLists,
    FilteredTemplateGroup,
    FormLists,
    LongCompanionEntry,
    SplitDeferredForms,
)
from polmorfex.pipeline.form_cleanup.section_state import SectionState
from polmorfex.pipeline.form_cleanup.template_filter_rule import (
    TemplateFilterRule,
)
from polmorfex.pipeline.sense_coverage import covers, decode_sense
from polmorfex.pipeline.singleton_lists import collapse_uniform_cell

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from polmorfex.pipeline.form_cleanup.dictionary_column_spec import (
        DictionaryColumnSpec,
    )
    from polmorfex.pipeline.form_cleanup.form_deferral_rule import (
        FormDeferralRule,
    )
    from polmorfex.pipeline.form_cleanup.form_item import FormItem
    from polmorfex.pipeline.form_cleanup.forms_sense_index_rule import (
        FormsSenseIndexRule,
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
) -> FilteredTemplateGroup:
    """Drop excluded template entries across synchronized columns."""
    name_cell = row.get(rule.name_column, "")
    if not name_cell:
        return FilteredTemplateGroup(dict(row), 0)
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
        return FilteredTemplateGroup(dict(row), 0)
    updated = dict(row)
    if not kept:
        for col in rule.columns:
            updated[col] = ""
        return FilteredTemplateGroup(updated, removed)
    for col in rule.columns:
        cell = row.get(col, "")
        if not cell:
            continue
        items = json.loads(cell)
        updated[col] = json_text([items[i] for i in kept])
    return FilteredTemplateGroup(updated, removed)


def companion_tables_for(
    source: str, columns: Sequence[str]
) -> tuple[CompanionTableMatch, ...]:
    """Return companion-table specs and their matched ``columns``."""
    configured = COMPANION_TABLES.get(source, ())
    if not configured:
        return ()
    present = set(columns)
    result: list[CompanionTableMatch] = []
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
            result.append(CompanionTableMatch(spec, matched))
    return tuple(result)


def iter_long_companion_file(
    path: Path, key_col: str, long_col: str, val_col: str
) -> Iterator[LongCompanionEntry]:
    """Stream grouped ``(row_num, {val_col: json_list})`` entries."""
    current_row: int | None = None
    items: list[object] = []
    for batch in read_tsv_batches_arrow(path, [key_col, long_col]):
        keys = str_column(batch, key_col)
        vals = str_column(batch, long_col)
        for key_s, val_s in zip(keys, vals, strict=True):
            row_num = int(key_s)
            if current_row is not None and row_num != current_row:
                yield LongCompanionEntry(
                    current_row, {val_col: json_text(items)}
                )
                items = []
            current_row = row_num
            items.append(json.loads(val_s))
    if current_row is not None:
        yield LongCompanionEntry(current_row, {val_col: json_text(items)})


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
) -> DeduplicatedListGroup:
    """Deduplicate synchronized lifted-list ``columns`` in order."""
    if not columns or not any(row.get(col, "") for col in columns):
        return DeduplicatedListGroup(dict(row), 0)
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
        return DeduplicatedListGroup(dict(row), 0)
    updated = dict(row)
    for col, items in zip(columns, lists, strict=True):
        updated[col] = json_text([items[i] for i in kept])
    return DeduplicatedListGroup(updated, removed)


def deduplicate_row_lists(
    row: Mapping[str, str],
    groups: Mapping[str, Sequence[str]],
) -> DeduplicatedRowLists:
    """Deduplicate all configured lifted-list groups in ``row``."""
    if not groups:
        return DeduplicatedRowLists(dict(row), {})
    updated = dict(row)
    removed_by_group: dict[str, int] = {}
    for group, cols in groups.items():
        group_result = deduplicate_list_group(updated, cols)
        updated = group_result.row
        if group_result.removed:
            removed_by_group[group] = group_result.removed
    return DeduplicatedRowLists(updated, removed_by_group)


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
        split = [str(name) for name in meta.get("value_columns", ())]
        val_cols = split or [str(meta["value_column"])]
        lookup: dict[str, str] = {}
        for batch in read_tsv_batches_arrow(dict_path, [key_col, *val_cols]):
            keys = str_column(batch, key_col)
            vals = [str_column(batch, name) for name in val_cols]
            values = (
                (f"[{','.join(cells)}]" for cells in zip(*vals, strict=True))
                if split
                else vals[0]
            )
            lookup.update(zip(keys, values, strict=True))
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


def form_deferral_rule_for(
    source: str, columns: Sequence[str]
) -> FormDeferralRule | None:
    """Return the form-deferral rule for ``source`` if columns exist."""
    rule: FormDeferralRule | None = FORM_DEFERRAL_RULES.get(source)
    if rule is None:
        return None
    present = set(columns)
    if not set(rule.columns) <= present:
        return None
    return rule


def flush_section(
    section: SectionState,
    lists: FormLists,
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


def apply_header_item(
    section: SectionState,
    idx: int,
    form_val: str | None,
    item_tags: set[str],
) -> None:
    """Update ``section`` fields from a table-header item."""
    text = form_val
    if "table-tags" in item_tags:
        section.table_tags = text
    elif "inflection-template" in item_tags:
        section.inflection_template = text
    elif "class" in item_tags:
        section.table_class = text
    section.header_indices.append(idx)


def starts_new_section(section: SectionState, item_tags: set[str]) -> bool:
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


def load_form_lists(
    row: Mapping[str, str], columns: tuple[str, str, str]
) -> FormLists | None:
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
    return FormLists(forms, sources, tags_list)


def split_deferred_forms(
    row: Mapping[str, str], rule: FormDeferralRule
) -> SplitDeferredForms:
    """Split malformed form items out of ``row`` keeping table headers.

    Active ``forms.{form,source,tags}`` remain synchronized and keep
    table headers whenever at least one valid form stays in that table.
    Headers whose forms were all deferred move with
    ``ORPHANED_HEADER_REASON``.
    """
    loaded = load_form_lists(row, rule.columns)
    if loaded is None:
        return SplitDeferredForms(dict(row), ())
    forms, sources, tags_list = loaded
    if not any(
        isinstance(tags, list) and rule.defer_tag in tags for tags in tags_list
    ):
        return SplitDeferredForms(dict(row), ())

    kept_set: set[int] = set()
    deferred: list[DeferredFormRow] = []
    section = SectionState()

    for idx, (fm, src, tags) in enumerate(
        zip(forms, sources, tags_list, strict=True)
    ):
        item_tags = (
            {str(tag) for tag in tags} if isinstance(tags, list) else set()
        )
        if rule.header_tags & item_tags:
            if starts_new_section(section, item_tags):
                flush_section(section, loaded, kept_set, deferred)
                section = SectionState()
            apply_header_item(
                section, idx, fm if isinstance(fm, str) else None, item_tags
            )
            kept_set.add(idx)
            continue
        reason = ERROR_FORM_REASON if rule.defer_tag in item_tags else ""
        if reason:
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
                    reason=reason,
                )
            )
            continue
        section.kept_forms += 1
        kept_set.add(idx)

    flush_section(section, loaded, kept_set, deferred)
    deferred.sort(key=lambda item: item.form_index)
    kept_indices = sorted(kept_set)

    updated = dict(row)
    write_kept_forms(updated, rule.columns, loaded, kept_indices)
    return SplitDeferredForms(updated, tuple(deferred))


def write_kept_forms(
    cells: dict[str, str],
    columns: tuple[str, str, str],
    loaded: FormLists,
    kept_indices: Sequence[int],
) -> None:
    """Write the ``kept_indices`` items of ``loaded`` into ``cells``."""
    for column, values in zip(columns, loaded, strict=True):
        cells[column] = (
            json_text([values[i] for i in kept_indices])
            if kept_indices
            else ""
        )


def merge_deferred_forms(
    active_forms: Sequence[object],
    active_sources: Sequence[object],
    active_tags: Sequence[object],
    deferred_rows: Sequence[FormItem],
) -> FormLists:
    """Rebuild original ``forms.*`` lists from active and moved."""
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
    return FormLists(forms, sources, tags)


def forms_source_rule_for(
    source: str, columns: Sequence[str]
) -> FormsSourceRule | None:
    """Return the derived ``forms.source`` rule if columns exist."""
    rule: FormsSourceRule | None = DERIVED_FORMS_SOURCE_RULES.get(source)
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


def decode_forms_source_list(cell: str, expected_len: int) -> list[object]:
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


def decode_str_cell(cell: str) -> str:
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
    actual = decode_forms_source_list(
        row.get(rule.source_column, ""), len(tags_list)
    )
    predicted = predict_forms_source(
        tags_list,
        decode_str_cell(row.get(rule.template_column, "")),
        decode_str_cell(row.get(rule.pos_column, "")),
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


def iter_forms_source_exceptions(
    path: Path, source_col: str, dropped: Mapping[str, str] | None
) -> Iterator[tuple[int, str]]:
    """Stream ``(record_row, forms.source)`` exception pairs."""
    columns = ["record_row", source_col]
    for batch in read_tsv_batches_arrow(path, columns, dropped):
        rows = str_column(batch, "record_row")
        vals = str_column(batch, source_col)
        for row_s, val_s in zip(rows, vals, strict=True):
            yield int(row_s), val_s


def forms_sense_index_rule_for(
    source: str, columns: Sequence[str]
) -> FormsSenseIndexRule | None:
    """Return the derived ``forms.sense_index`` rule if present."""
    rule: FormsSenseIndexRule | None = DERIVED_FORMS_SENSE_INDEX_RULES.get(
        source
    )
    if rule is None:
        return None
    required = {rule.target_column, rule.source_column, rule.forms_column}
    if not required <= set(columns):
        return None
    return rule


def covers_row_sense(target_cell: str, source_cell: str) -> bool:
    """Tell whether every value of the list covers the row sense."""
    sense = decode_sense(source_cell)
    value = json.loads(target_cell)
    values = value if isinstance(value, list) else [value]
    return bool(sense) and all(
        isinstance(item, str) and covers(item, sense) for item in values
    )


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
    if target_cell and (
        target_cell == source_cell
        or covers_row_sense(target_cell, source_cell)
    ):
        return None, True
    if not target_cell:
        return "", False
    return collapse_uniform_cell(target_cell), False


def derived_forms_sense_index_summary(
    rule: FormsSenseIndexRule,
    matched_rows: int,
    exceptions_entry: dict[str, Any] | None,
    range_replaced_rows: int = 0,
) -> dict[str, Any]:
    """Build ``derived_forms_sense_index`` metadata dictionary."""
    entry: dict[str, Any] = {
        "column": rule.target_column,
        "source_column": rule.source_column,
        "forms_column": rule.forms_column,
        "matched_rows": matched_rows,
        "range_replaced_rows": range_replaced_rows,
    }
    if exceptions_entry is not None:
        entry["exceptions_file"] = exceptions_entry
    return entry
