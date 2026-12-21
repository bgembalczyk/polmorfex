"""Stage 00b cleanup helpers for lifted ``forms.*`` columns.

This module isolates malformed inflection-form items (such as
``error-unrecognized-form`` rows produced by ``pl-adecl``) into a
separate deferred TSV table while keeping synchronized active form
lists and preserving inflection-table header context.
"""

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.pipeline.singleton_lists import json_text

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

DEFERRED_FORMS_KEY = "deferred_forms_file"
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


FORM_DEFERRAL_RULES: dict[str, FormDeferralRule] = {
    "kaikki_enwiktionary": FormDeferralRule(
        table_name="forms",
        defer_tag="error-unrecognized-form",
    ),
}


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
