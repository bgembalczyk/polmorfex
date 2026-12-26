"""Restores computable forms.source lists in stage 00c."""

import json
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import json_text
from polmorfex.pipeline.constants import DROPPED_COLUMNS_KEY
from polmorfex.pipeline.form_cleanup.constants import (
    DERIVED_FORMS_SOURCE_KEY,
    FORMS_SOURCE_NULL_TAGS,
)
from polmorfex.pipeline.form_cleanup.exception_stream_restorer import (
    ExceptionStreamRestorer,
)
from polmorfex.pipeline.form_cleanup.forms_source_rule import FormsSourceRule
from polmorfex.pipeline.form_cleanup.functions import (
    decode_forms_source_list,
    decode_str_cell,
    iter_forms_source_exceptions,
    predict_forms_source,
    resolve_dictionary_path,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path


class FormsSourceRestorer(ExceptionStreamRestorer):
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
            stream = iter_forms_source_exceptions(
                exc_path,
                self._rule.source_column,
                exc_meta.get(DROPPED_COLUMNS_KEY),
            )
            self._stream = stream
            self._head = next(stream, None)

    def restore_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Reconstruct ``forms.source`` for 1-based ``row_num``."""
        if not self._active:
            return
        exc_cell = self._take_exception(row_num)
        rule = self._rule
        tags_cell = cells.get(rule.tags_column, "")
        if not tags_cell:
            cells[rule.source_column] = exc_cell or ""
            return
        tags_list = cast("list[object]", json.loads(tags_cell))
        if exc_cell is not None:
            expanded = decode_forms_source_list(exc_cell, len(tags_list))
            cells[rule.source_column] = json_text(expanded)
            return
        predicted = predict_forms_source(
            tags_list,
            decode_str_cell(cells.get(rule.template_column, "")),
            decode_str_cell(cells.get(rule.pos_column, "")),
            rule,
        )
        cells[rule.source_column] = json_text(predicted)
