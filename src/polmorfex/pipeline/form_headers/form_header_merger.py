"""Stream-restore extracted form-table headers for Stage 00c."""

import json
from typing import TYPE_CHECKING, Any

from polmorfex.core.io import (
    json_text,
    read_tsv_batches_arrow,
    str_column,
)
from polmorfex.pipeline.form_cleanup import (
    merge_deferred_forms,
    resolve_dictionary_path,
)
from polmorfex.pipeline.form_headers.constants import (
    DEFAULT_CONJUGATION_SOURCE,
    DEFAULT_CONJUGATION_TEMPLATE,
    DEFAULT_HEADER_SOURCE,
    DEFAULT_TABLE_TAG,
    FORM_HEADERS_KEY,
    NO_HEADERS_SENTINEL,
    VERB_ASPECT_TABLE_TAGS,
)
from polmorfex.pipeline.form_headers.form_header_row import FormHeaderRow
from polmorfex.pipeline.form_headers.functions import (
    conjugation_headers,
    decode_template_name,
    default_headers,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence
    from pathlib import Path


def _iter_header_groups(
    path: Path,
) -> Iterator[tuple[int, list[FormHeaderRow]]]:
    """Stream ``(record_row, headers)`` groups from a headers TSV."""
    current_row: int | None = None
    group: list[FormHeaderRow] = []
    cols = ["record_row", "form_index", "form", "source", "tags"]
    for batch in read_tsv_batches_arrow(path, cols):
        row_nums = str_column(batch, "record_row")
        indices = str_column(batch, "form_index")
        forms = str_column(batch, "form")
        sources = str_column(batch, "source")
        tags_col = str_column(batch, "tags")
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
    out_forms, out_sources, out_tags = merge_deferred_forms(
        rem_forms, rem_sources, rem_tags, headers
    )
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
            stream = _iter_header_groups(hdr_path)
            self._stream = stream
            self._head = next(stream, None)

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
        template_name = decode_template_name(cells.get(self._template_col, ""))
        if template_name is not None:
            _reinsert_headers(
                cells,
                self._columns,
                default_headers(
                    template_name,
                    self._default_table_tag,
                    self._default_source,
                ),
            )
            return
        if self._conj_rule is not None:
            conj = conjugation_headers(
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
