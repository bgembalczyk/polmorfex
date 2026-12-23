"""Stage 00b extraction of inflection-table headers from ``forms.*``.

In Kaikki EN, nearly every inflection table begins with two redundant
technical entries (``no-table-tags`` with ``["table-tags"]`` and the
template name matching ``inflection_templates.name`` with
``["inflection-template"]``). This module strips all table-header items
(``table-tags``, ``inflection-template``, ``class``) from active
``forms.{form,source,tags}``, records standard headers once in
``SUMMARY.yaml`` metadata, writes non-standard headers to
``form_table_headers.tsv``, and streams them back in Stage 00c.
"""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import read_tsv_batches_arrow
from polmorfex.core.source_flags.registry import (
    SourceRegistry,
)
from polmorfex.pipeline.form_cleanup import (
    TABLE_HEADER_TAGS,
    resolve_dictionary_path,
)
from polmorfex.pipeline.singleton_lists import json_text

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence
    from pathlib import Path

FORM_HEADERS_KEY = "form_table_headers"
FORM_HEADER_COLUMNS: tuple[str, ...] = (
    "record_row",
    "form_index",
    "form",
    "source",
    "tags",
)
FORM_HEADER_JSON_COLUMNS: tuple[str, ...] = (
    "form",
    "source",
    "tags",
)
NO_HEADERS_SENTINEL = -1
DEFAULT_TABLE_TAG = "no-table-tags"
DEFAULT_HEADER_SOURCE = "declension"
DEFAULT_CONJUGATION_SOURCE = "conjugation"
DEFAULT_CONJUGATION_TEMPLATE = "l"
VERB_ASPECT_TABLE_TAGS: dict[str, str] = {
    "impf": "imperfective",
    "pf": "perfective",
}


@dataclass(frozen=True, slots=True)
class FormHeaderRule:
    """Rule extracting technical table headers from ``forms.*``."""

    table_name: str = "form_table_headers"
    template_column: str = "inflection_templates.name"
    columns: tuple[str, str, str] = (
        "forms.form",
        "forms.source",
        "forms.tags",
    )
    header_tags: frozenset[str] = TABLE_HEADER_TAGS
    default_table_tag: str = DEFAULT_TABLE_TAG
    default_source: str = DEFAULT_HEADER_SOURCE


FORM_HEADER_RULES: SourceRegistry[FormHeaderRule] = SourceRegistry(
    "FORM_HEADER_RULES",
    {
        "kaikki_enwiktionary": FormHeaderRule(),
    },
)


def form_header_rule_for(
    source: str, columns: Sequence[str]
) -> FormHeaderRule | None:
    """Return the form-header rule for ``source`` if columns exist."""
    rule = FORM_HEADER_RULES.get(source)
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


@dataclass(frozen=True, slots=True)
class FormHeaderRow:
    """One extracted technical header item from ``forms.*``."""

    form_index: int
    form: object
    source: object
    tags: object

    def to_cells(self, record_row: int) -> tuple[str, ...]:
        """Format this header entry as a TSV row tuple."""
        if self.form_index == NO_HEADERS_SENTINEL:
            return (
                str(record_row),
                str(NO_HEADERS_SENTINEL),
                "",
                "",
                "",
            )
        tags_val: object = (
            self.tags[0]
            if isinstance(self.tags, list) and len(self.tags) == 1
            else self.tags
        )
        return (
            str(record_row),
            str(self.form_index),
            json_text(self.form),
            json_text(self.source),
            json_text(tags_val),
        )


def _decode_template_name(cell: str) -> str | None:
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


def _default_headers(
    template_name: str,
    table_tag: str = DEFAULT_TABLE_TAG,
    source: str = DEFAULT_HEADER_SOURCE,
) -> tuple[FormHeaderRow, FormHeaderRow]:
    """Return the standard two-item inflection-table header pair."""
    return (
        FormHeaderRow(0, table_tag, source, ["table-tags"]),
        FormHeaderRow(1, template_name, source, ["inflection-template"]),
    )


def _conjugation_headers(
    pos_cell: str,
    aspect_cell: str,
    aspect_tags: Mapping[str, str] = VERB_ASPECT_TABLE_TAGS,
    source: str = DEFAULT_CONJUGATION_SOURCE,
    template_form: str = DEFAULT_CONJUGATION_TEMPLATE,
) -> tuple[FormHeaderRow, FormHeaderRow] | None:
    """Return default verb-conjugation headers when applicable."""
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
        return header_tuple == _default_headers(
            template_name, rule.default_table_tag, rule.default_source
        )
    conj_expected = _conjugation_headers(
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
    form_col, source_col, tags_col = rule.columns
    tags_cell = row.get(tags_col, "")
    if not tags_cell:
        return dict(row), (), False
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

    headers: list[FormHeaderRow] = []
    kept_indices: list[int] = []
    for idx, (fm, src, tags) in enumerate(
        zip(forms, sources, tags_list, strict=True)
    ):
        if isinstance(tags, list) and (rule.header_tags & set(tags)):
            headers.append(FormHeaderRow(idx, fm, src, tags))
        else:
            kept_indices.append(idx)

    template_name = _decode_template_name(row.get(rule.template_column, ""))
    if not headers:
        if (
            template_name is not None
            or _conjugation_headers(
                row.get("pos", ""), row.get("head_templates.args.1", "")
            )
            is not None
        ):
            sentinel = FormHeaderRow(NO_HEADERS_SENTINEL, None, None, None)
            return dict(row), (sentinel,), False
        return dict(row), (), False

    updated = dict(row)
    if kept_indices:
        updated[form_col] = json_text([forms[i] for i in kept_indices])
        updated[source_col] = json_text([sources[i] for i in kept_indices])
        updated[tags_col] = json_text([tags_list[i] for i in kept_indices])
    else:
        updated[form_col] = ""
        updated[source_col] = ""
        updated[tags_col] = ""

    if kept_indices and _matches_default_headers(
        row, rule, template_name, headers
    ):
        return updated, (), True
    return updated, tuple(headers), False


def _iter_header_groups(
    path: Path,
) -> Iterator[tuple[int, list[FormHeaderRow]]]:
    """Stream ``(record_row, headers)`` groups from a headers TSV."""
    current_row: int | None = None
    group: list[FormHeaderRow] = []
    cols = ["record_row", "form_index", "form", "source", "tags"]
    for batch in read_tsv_batches_arrow(path, cols):
        row_nums = cast("list[str]", batch.column("record_row").to_pylist())
        indices = cast("list[str]", batch.column("form_index").to_pylist())
        forms = cast("list[str]", batch.column("form").to_pylist())
        sources = cast("list[str]", batch.column("source").to_pylist())
        tags_col = cast("list[str]", batch.column("tags").to_pylist())
        for r_s, i_s, fm_s, src_s, tg_s in zip(
            row_nums, indices, forms, sources, tags_col, strict=True
        ):
            rec_num = int(r_s)
            idx = int(i_s)
            if idx == NO_HEADERS_SENTINEL:
                item = FormHeaderRow(NO_HEADERS_SENTINEL, None, None, None)
            else:
                parsed_tags = json.loads(tg_s)
                if not isinstance(parsed_tags, list):
                    parsed_tags = [parsed_tags]
                item = FormHeaderRow(
                    idx,
                    json.loads(fm_s),
                    json.loads(src_s),
                    parsed_tags,
                )
            if current_row is not None and rec_num != current_row:
                yield current_row, group
                group = []
            current_row = rec_num
            group.append(item)
    if current_row is not None:
        yield current_row, group


def _reinsert_headers(
    cells: dict[str, str],
    columns: tuple[str, str, str],
    headers: Sequence[FormHeaderRow],
) -> None:
    """Reinsert ``headers`` at their original indices in ``cells``."""
    form_col, source_col, tags_col = columns
    if cells.get(form_col, ""):
        rem_forms: list[object] = json.loads(cells[form_col])
        rem_sources: list[object] = json.loads(cells[source_col])
        rem_tags: list[object] = json.loads(cells[tags_col])
    else:
        rem_forms, rem_sources, rem_tags = [], [], []
    by_idx = {h.form_index: h for h in headers}
    total = len(rem_forms) + len(headers)
    rem_iter = iter(zip(rem_forms, rem_sources, rem_tags, strict=True))
    out_forms: list[object] = []
    out_sources: list[object] = []
    out_tags: list[object] = []
    for idx in range(total):
        hdr = by_idx.get(idx)
        if hdr is not None:
            out_forms.append(hdr.form)
            out_sources.append(hdr.source)
            out_tags.append(hdr.tags)
        else:
            fm, src, tgs = next(rem_iter)
            out_forms.append(fm)
            out_sources.append(src)
            out_tags.append(tgs)
    cells[form_col] = json_text(out_forms)
    cells[source_col] = json_text(out_sources)
    cells[tags_col] = json_text(out_tags)


class FormHeaderMerger:
    """Stream-restore extracted form-table headers for Stage 00c."""

    def __init__(self, table_path: Path, summary: Mapping[str, Any]) -> None:
        """Open the optional exceptions TSV and load default rule."""
        meta: Mapping[str, Any] | None = summary.get(FORM_HEADERS_KEY)
        self._active = meta is not None
        self._stream: Iterator[tuple[int, list[FormHeaderRow]]] | None = None
        self._head: tuple[int, list[FormHeaderRow]] | None = None
        self._columns: tuple[str, str, str] = (
            "forms.form",
            "forms.source",
            "forms.tags",
        )
        self._template_col = "inflection_templates.name"
        self._default_table_tag = DEFAULT_TABLE_TAG
        self._default_source = DEFAULT_HEADER_SOURCE
        self._conj_rule: Mapping[str, Any] | None = None
        if meta is None:
            return
        rule_meta: Mapping[str, Any] = meta.get("default_rule", {})
        if cols := rule_meta.get("columns"):
            self._columns = (str(cols[0]), str(cols[1]), str(cols[2]))
        if tmpl_col := rule_meta.get("template_column"):
            self._template_col = str(tmpl_col)
        if tag := rule_meta.get("default_table_tag"):
            self._default_table_tag = str(tag)
        if src := rule_meta.get("default_source"):
            self._default_source = str(src)
        if conj := rule_meta.get("conjugation_rule"):
            self._conj_rule = conj
        if rel_path := meta.get("path"):
            hdr_path = resolve_dictionary_path(
                table_path, str(summary["path"]), str(rel_path)
            )
            self._stream = _iter_header_groups(hdr_path)
            self._head = next(self._stream, None)

    @property
    def active(self) -> bool:
        """Return whether form-header restoration is active."""
        return self._active

    def merge_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Restore form-table headers for 1-based ``row_num``."""
        if not self._active:
            return
        if self._head is not None and self._head[0] == row_num:
            _, headers = self._head
            self._head = (
                next(self._stream, None) if self._stream is not None else None
            )
            if (
                len(headers) == 1
                and headers[0].form_index == NO_HEADERS_SENTINEL
            ):
                return
            _reinsert_headers(cells, self._columns, headers)
            return
        if not cells.get(self._columns[0], ""):
            return
        template_name = _decode_template_name(
            cells.get(self._template_col, "")
        )
        if template_name is not None:
            _reinsert_headers(
                cells,
                self._columns,
                _default_headers(
                    template_name,
                    self._default_table_tag,
                    self._default_source,
                ),
            )
            return
        if self._conj_rule is not None:
            conj = _conjugation_headers(
                cells.get("pos", ""),
                cells.get(
                    str(
                        self._conj_rule.get(
                            "aspect_column", "head_templates.args.1"
                        )
                    ),
                    "",
                ),
                self._conj_rule.get(
                    "aspect_table_tags", VERB_ASPECT_TABLE_TAGS
                ),
                str(self._conj_rule.get("source", DEFAULT_CONJUGATION_SOURCE)),
                str(
                    self._conj_rule.get(
                        "template_form", DEFAULT_CONJUGATION_TEMPLATE
                    )
                ),
            )
            if conj is not None:
                _reinsert_headers(cells, self._columns, conj)
