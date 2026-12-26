"""Functions of the form-headers extraction package."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.form_cleanup import load_form_lists, write_kept_forms
from polmorfex.pipeline.form_headers.constants import (
    DEFAULT_CONJUGATION_SOURCE,
    DEFAULT_CONJUGATION_TEMPLATE,
    DEFAULT_HEADER_SOURCE,
    DEFAULT_TABLE_TAG,
    FORM_HEADER_RULES,
    NO_HEADERS_SENTINEL,
    VERB_ASPECT_TABLE_TAGS,
)
from polmorfex.pipeline.form_headers.form_header_row import FormHeaderRow

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from polmorfex.pipeline.form_headers.form_header_rule import (
        FormHeaderRule,
    )


def form_header_rule_for(
    source: str, columns: Sequence[str]
) -> FormHeaderRule | None:
    """Return the form-header rule for ``source`` if columns exist."""
    rule: FormHeaderRule | None = FORM_HEADER_RULES.get(source)
    if rule is None:
        return None
    present = set(columns)
    if not set(rule.columns) <= present:
        return None
    if (
        rule.template_column not in present
        and not {"pos", "head_templates.args.1"} <= present
    ):
        return None
    return rule


def decode_template_name(cell: str) -> str | None:
    """Decode ``inflection_templates.name`` (unwrapped or rewrapped)."""
    if not cell:
        return None
    parsed = json.loads(cell)
    if isinstance(parsed, str):
        return parsed
    if (
        isinstance(parsed, list)
        and len(parsed) == 1
        and isinstance(parsed[0], str)
    ):
        return parsed[0]
    return None


def default_headers(
    template_name: str,
    table_tag: str = DEFAULT_TABLE_TAG,
    source: str = DEFAULT_HEADER_SOURCE,
) -> tuple[FormHeaderRow, FormHeaderRow]:
    """Return the standard two-item inflection-table header pair."""
    return (
        FormHeaderRow(0, table_tag, source, ["table-tags"]),
        FormHeaderRow(1, template_name, source, ["inflection-template"]),
    )


def conjugation_headers(
    pos_cell: str,
    aspect_cell: str,
    aspect_tags: Mapping[str, str] | None = None,
    source: str = DEFAULT_CONJUGATION_SOURCE,
    template_form: str = DEFAULT_CONJUGATION_TEMPLATE,
) -> tuple[FormHeaderRow, FormHeaderRow] | None:
    """Return default verb-conjugation headers when applicable."""
    if aspect_tags is None:
        aspect_tags = VERB_ASPECT_TABLE_TAGS
    if not pos_cell or not aspect_cell:
        return None
    if str(json.loads(pos_cell)) != "verb":
        return None
    aspect = str(json.loads(aspect_cell))
    table_tag = aspect_tags.get(aspect)
    if table_tag is None:
        return None
    return (
        FormHeaderRow(0, table_tag, source, ["table-tags"]),
        FormHeaderRow(1, template_form, source, ["inflection-template"]),
    )


def default_rule_summary(rule: FormHeaderRule) -> dict[str, Any]:
    """Return the ``default_rule`` metadata dictionary for ``rule``."""
    return {
        "columns": list(rule.columns),
        "template_column": rule.template_column,
        "default_table_tag": rule.default_table_tag,
        "default_source": rule.default_source,
        "tags_unwrapped": True,
        "headers": [
            {
                "form_index": 0,
                "form": rule.default_table_tag,
                "source": rule.default_source,
                "tags": ["table-tags"],
            },
            {
                "form_index": 1,
                "form_from_column": rule.template_column,
                "source": rule.default_source,
                "tags": ["inflection-template"],
            },
        ],
        "conjugation_rule": {
            "pos": "verb",
            "aspect_column": "head_templates.args.1",
            "aspect_table_tags": dict(VERB_ASPECT_TABLE_TAGS),
            "source": DEFAULT_CONJUGATION_SOURCE,
            "template_form": DEFAULT_CONJUGATION_TEMPLATE,
        },
    }


def _matches_default_headers(
    row: Mapping[str, str],
    rule: FormHeaderRule,
    template_name: str | None,
    headers: Sequence[FormHeaderRow],
) -> bool:
    """Return whether ``headers`` match a configured default rule."""
    header_tuple = tuple(headers)
    if template_name is not None:
        return header_tuple == default_headers(
            template_name, rule.default_table_tag, rule.default_source
        )
    conj_expected = conjugation_headers(
        row.get("pos", ""), row.get("head_templates.args.1", "")
    )
    return conj_expected is not None and header_tuple == conj_expected


def extract_form_headers(
    row: Mapping[str, str], rule: FormHeaderRule
) -> tuple[dict[str, str], tuple[FormHeaderRow, ...], bool]:
    """Strip technical table headers from ``forms.{form,source,tags}``.

    Returns ``(updated_row, exception_headers, is_standard)``. Standard
    two-item headers matching ``inflection_templates.name`` are omitted
    from the exceptions TSV and reconstructed from metadata.
    """
    loaded = load_form_lists(row, rule.columns)
    if loaded is None:
        return dict(row), (), False
    forms, sources, tags_list = loaded

    headers: list[FormHeaderRow] = []
    kept_indices: list[int] = []
    for idx, (fm, src, tags) in enumerate(
        zip(forms, sources, tags_list, strict=True)
    ):
        if isinstance(tags, list) and (rule.header_tags & set(tags)):
            headers.append(FormHeaderRow(idx, fm, src, tags))
        else:
            kept_indices.append(idx)

    template_name = decode_template_name(row.get(rule.template_column, ""))
    if not headers:
        if (
            template_name is not None
            or conjugation_headers(
                row.get("pos", ""), row.get("head_templates.args.1", "")
            )
            is not None
        ):
            sentinel = FormHeaderRow(NO_HEADERS_SENTINEL, None, None, None)
            return dict(row), (sentinel,), False
        return dict(row), (), False

    updated = dict(row)
    write_kept_forms(updated, rule.columns, loaded, kept_indices)

    if kept_indices and _matches_default_headers(
        row, rule, template_name, headers
    ):
        return updated, (), True
    return updated, tuple(headers), False
