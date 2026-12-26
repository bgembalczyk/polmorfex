"""Restores derived forms.sense_index lists in stage 00c."""

import json
from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import json_text
from polmorfex.pipeline.constants import DROPPED_COLUMNS_KEY
from polmorfex.pipeline.form_cleanup.constants import (
    DERIVED_FORMS_SENSE_INDEX_KEY,
)
from polmorfex.pipeline.form_cleanup.exception_stream_restorer import (
    ExceptionStreamRestorer,
)
from polmorfex.pipeline.form_cleanup.forms_sense_index_rule import (
    FormsSenseIndexRule,
)
from polmorfex.pipeline.form_cleanup.functions import (
    decode_forms_source_list,
    decode_str_cell,
    iter_forms_source_exceptions,
    resolve_dictionary_path,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path


class FormsSenseIndexRestorer(ExceptionStreamRestorer):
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
            stream = iter_forms_source_exceptions(
                exc_path,
                self._rule.target_column,
                exc_meta.get(DROPPED_COLUMNS_KEY),
            )
            self._stream = stream
            self._head = next(stream, None)

    def restore_into(self, row_num: int, cells: dict[str, str]) -> None:
        """Reconstruct ``forms.sense_index`` for 1-based ``row_num``."""
        if not self._active:
            return
        exc_cell = self._take_exception(row_num)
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
            expanded = decode_forms_source_list(exc_cell, length)
            cells[rule.target_column] = json_text(expanded)
            return
        default_val = decode_str_cell(cells.get(rule.source_column, ""))
        if not default_val:
            cells[rule.target_column] = ""
            return
        cells[rule.target_column] = json_text([default_val] * length)
