"""The ``TableTsvWriter`` class of the ``source_words`` stage."""

import json
from typing import TYPE_CHECKING, Any, Self, override

from polmorfex.core.io import SampledTsvWriter
from polmorfex.pipeline.constants import DROPPED_COLUMNS_KEY
from polmorfex.pipeline.etymology_cleanup import (
    ETYMOLOGY_LINK_COLUMNS,
    ETYMOLOGY_LINK_JSON_COLUMNS,
    ETYMOLOGY_NODE_COLUMNS,
    ETYMOLOGY_NODE_DEFAULTS,
    ETYMOLOGY_NODE_JSON_COLUMNS,
)
from polmorfex.pipeline.form_cleanup import (
    DEFERRED_FORM_COLUMNS,
    DEFERRED_FORM_JSON_COLUMNS,
    ROW_KEY_COLUMNS,
    CompanionTableSpec,
    DictionaryColumnSpec,
)
from polmorfex.pipeline.form_headers import (
    FORM_HEADER_COLUMNS,
    FORM_HEADER_JSON_COLUMNS,
    FormHeaderRule,
    default_rule_summary,
)
from polmorfex.pipeline.sense_id import (
    SPLIT_ID_COLUMNS_KEY,
    SplitIdSpec,
    expand_column_names,
    split_id_metadata,
)
from polmorfex.pipeline.singleton_lists import DEFER_METADATA_COLUMNS

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from contextlib import ExitStack
    from pathlib import Path


class TableTsvWriter(SampledTsvWriter):
    """A source-words table TSV that knows how to summarize itself.

    ``dropped`` names the columns which the file leaves out, as each of
    them holds one cell; the summary keeps that cell.
    """

    logical: tuple[str, ...] = ()
    left_out: dict[int, tuple[str, str]]

    @classmethod
    @override
    def open(
        cls,
        stack: ExitStack,
        target: Path,
        columns: list[str],
        dropped: Mapping[str, str] | None = None,
    ) -> Self:
        """Open this writer for ``target`` and its sample."""
        cells = dropped or {}
        writer = super().open(
            stack, target, [name for name in columns if name not in cells]
        )
        writer.logical = tuple(columns)
        writer.left_out = {
            index: (name, cells[name])
            for index, name in enumerate(columns)
            if name in cells
        }
        return writer

    def _without_left_out(self, cells: Sequence[str]) -> list[str]:
        return [
            cell
            for index, cell in enumerate(cells)
            if index not in self.left_out
        ]

    @override
    def write_public(
        self,
        values: tuple[str, ...],
        public: list[str] | None,
        *,
        sampled: bool,
        key: str | None = None,
    ) -> None:
        """Write the row without the left out columns."""
        if self.left_out:
            for index, (name, cell) in self.left_out.items():
                if values[index] != cell:
                    msg = (
                        f"{self.path.name} leaves out {name!r}, which holds"
                        f" {values[index]!r} and not {cell!r}"
                    )
                    raise ValueError(msg)
            values = tuple(self._without_left_out(values))
            public = None if public is None else self._without_left_out(public)
        super().write_public(values, public, sampled=sampled, key=key)

    @override
    def summary(self, root: Path) -> dict[str, Any]:
        """Describe the table, with the cells which it leaves out."""
        entry = super().summary(root)
        if self.left_out:
            entry["columns"] = list(self.logical)
            entry[DROPPED_COLUMNS_KEY] = dict(self.left_out.values())
        return entry

    def deferred_summary(
        self,
        root: Path,
        columns: tuple[list[str], list[str]],
        reasons: dict[str, int],
        by_columns: dict[str, int],
    ) -> dict[str, Any]:
        """Return the summary dictionary of one deferred table."""
        all_columns, json_columns = columns
        entry = self.summary(root)
        entry["columns"] = [*all_columns, *DEFER_METADATA_COLUMNS]
        entry["json_columns"] = list(json_columns)
        entry["reasons"] = dict(sorted(reasons.items()))
        entry["by_columns"] = dict(sorted(by_columns.items()))
        return entry

    def deferred_forms_summary(
        self,
        root: Path,
        reasons: dict[str, int],
        affected_rows: int,
    ) -> dict[str, Any]:
        """Return the summary dictionary of a deferred-forms table."""
        entry = self.summary(root)
        entry["columns"] = list(DEFERRED_FORM_COLUMNS)
        entry["json_columns"] = list(DEFERRED_FORM_JSON_COLUMNS)
        entry["affected_rows"] = affected_rows
        entry["reasons"] = dict(sorted(reasons.items()))
        return entry

    def dictionary_summary(
        self,
        root: Path,
        spec: DictionaryColumnSpec,
    ) -> dict[str, Any]:
        """Return the summary dictionary of a dictionary table."""
        columns = spec.stored_columns
        entry = self.summary(root)
        entry["columns"] = [spec.key_column, *columns]
        entry["json_columns"] = list(columns) if spec.json_encoded else []
        entry["key_column"] = spec.key_column
        if spec.split_into:
            entry["value_columns"] = list(columns)
        else:
            entry["value_column"] = spec.dict_value_column
        if spec.element_wise:
            entry["element_wise"] = True
        if spec.sort_element_ids:
            entry["sorted"] = True
        if spec.implicit_tag:
            entry["implicit_tag"] = spec.implicit_tag
        if spec.sorted_list:
            entry["sorted"] = True
        if spec.dedup_slot_tags:
            entry["dedup_slot_tags"] = True
        return entry

    @staticmethod
    def companion_summary(
        root: Path,
        writer: SampledTsvWriter | None,
        spec: CompanionTableSpec,
        value_columns: tuple[str, ...],
        split_ids: dict[str, SplitIdSpec] | None = None,
    ) -> dict[str, Any]:
        """Return the summary dictionary of a companion TSV table."""
        entry: dict[str, Any] = {}
        splits = split_ids or {}
        if writer is not None:
            entry = writer.summary(root)
            if spec.long_format_column:
                raw_cols = [spec.key_column, spec.long_format_column]
                raw_json = [
                    *(
                        [spec.key_column]
                        if spec.key_column not in ROW_KEY_COLUMNS
                        else []
                    ),
                    spec.long_format_column,
                ]
            else:
                raw_cols = [
                    spec.key_column,
                    *spec.context_columns,
                    *value_columns,
                ]
                raw_json = [
                    *(
                        [spec.key_column]
                        if spec.key_column not in ROW_KEY_COLUMNS
                        else []
                    ),
                    *spec.context_columns,
                    *value_columns,
                ]
            entry["columns"] = expand_column_names(raw_cols, splits)
            entry["json_columns"] = expand_column_names(raw_json, splits)
            if comp_split := split_id_metadata(raw_cols, splits):
                entry[SPLIT_ID_COLUMNS_KEY] = comp_split
        entry["key_column"] = spec.key_column
        entry["value_columns"] = list(value_columns)
        if spec.long_format_column:
            entry["long_format_column"] = spec.long_format_column
        if spec.default_value:
            entry["default_value"] = spec.default_value
        return entry

    def etymology_nodes_summary(
        self,
        root: Path,
        affected_rows: int,
        *,
        constant: tuple[str, ...] = (),
    ) -> dict[str, Any]:
        """Return the summary dictionary of ``etymology_nodes.tsv``."""
        entry = self.summary(root)
        cols = [col for col in ETYMOLOGY_NODE_COLUMNS if col not in constant]
        for column in constant:
            entry[f"default_{column}"] = json.loads(
                ETYMOLOGY_NODE_DEFAULTS[column]
            )
        if constant:
            entry["bytes"] = self.path.stat().st_size
            sample_entry = entry.get("sample_file")
            if isinstance(sample_entry, dict):
                sample_entry["columns"] = [
                    col
                    for col in sample_entry["columns"]
                    if col not in constant
                ]
                sample_entry["bytes"] = self.sample_path.stat().st_size
        entry["columns"] = cols
        entry["json_columns"] = list(ETYMOLOGY_NODE_JSON_COLUMNS)
        entry["affected_rows"] = affected_rows
        return entry

    def etymology_links_summary(
        self,
        root: Path,
        affected_rows: int,
    ) -> dict[str, Any]:
        """Return the summary dictionary of ``etymology_links.tsv``."""
        entry = self.summary(root)
        entry["columns"] = list(ETYMOLOGY_LINK_COLUMNS)
        entry["json_columns"] = list(ETYMOLOGY_LINK_JSON_COLUMNS)
        entry["affected_rows"] = affected_rows
        return entry

    @staticmethod
    def form_headers_summary(
        root: Path,
        writer: SampledTsvWriter | None,
        rule: FormHeaderRule,
        counts: tuple[int, int],
    ) -> dict[str, Any]:
        """Return the summary dictionary of ``form_table_headers``."""
        affected_rows, standard_rows = counts
        entry: dict[str, Any] = {}
        if writer is not None:
            entry = writer.summary(root)
            entry["columns"] = list(FORM_HEADER_COLUMNS)
            entry["json_columns"] = list(FORM_HEADER_JSON_COLUMNS)
            entry["affected_rows"] = affected_rows
        entry["standard_rows"] = standard_rows
        entry["default_rule"] = default_rule_summary(rule)
        return entry
