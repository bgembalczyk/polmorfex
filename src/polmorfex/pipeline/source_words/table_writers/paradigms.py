"""Paradigm sidecars of the ``source_words`` stage."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.kaikki_deferral import (
    MULTIPLE_TEMPLATES_REASON,
    DeferredCells,
    alternative_reason,
    template_reason,
)
from polmorfex.pipeline.kaikki_en_cleanup import (
    ALTERNATIVE_COLUMNS,
    ALTERNATIVES_KEY,
    ALTERNATIVES_TABLE,
    ETYMOLOGY_LONG_COLUMNS,
    ETYMOLOGY_TEMPLATES_KEY,
    ETYMOLOGY_TEMPLATES_TABLE,
    FORM_COLUMNS,
    HEAD_ARG1_TAGS,
    HEAD_ARG_TAGS_KEY,
    HEAD_NAME_COLUMN,
    HEAD_NAME_EXCEPTIONS_COLUMNS,
    HEAD_NAME_EXCEPTIONS_TABLE,
    HEAD_NAME_KEY,
    INFLECTED_PART,
    INFLECTION_EXCEPTIONS_COLUMNS,
    INFLECTION_EXCEPTIONS_TABLE,
    INFLECTION_TEMPLATE_COLUMN,
    INFLECTION_TEMPLATE_KEY,
    KAIKKI_EN_SOURCE,
    PARADIGM_KEY,
    PARADIGM_PART,
    alternative_cells,
    etymology_templates_summary,
    head_name_summary,
    inflection_template_summary,
    long_etymology_cells,
    paradigm_summary,
    predict_head_name,
    predict_inflection_template,
    strip_head_arg_tags,
)

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.etymology_cleanup import (
        EtymologyNode,
    )
    from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter
    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


@dataclass(slots=True)
class Paradigms:
    """Paradigm sidecar writers: alternatives and long etymology."""

    files: TableFiles
    layout: ColumnLayout
    alternatives: dict[str, TableTsvWriter] = field(default_factory=dict)
    long_etymology: dict[str, TableTsvWriter] = field(
        default_factory=dict,
    )
    inflection_exceptions: dict[str, TableTsvWriter] = field(
        default_factory=dict,
    )
    head_name_exceptions: dict[str, TableTsvWriter] = field(
        default_factory=dict,
    )

    def compact_records(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> None:
        """Drop derivable values, keeping the inflection exceptions."""
        part = location[0]
        record_row, row = record
        if self.layout.derives_inflection(part):
            actual = row.get(INFLECTION_TEMPLATE_COLUMN, "")
            if actual != predict_inflection_template(row):
                writer = self.files.sidecar_writer(
                    stack,
                    self.inflection_exceptions,
                    location,
                    (
                        INFLECTION_EXCEPTIONS_TABLE,
                        INFLECTION_EXCEPTIONS_COLUMNS,
                    ),
                )
                values = (str(record_row), actual)
                self.files.write_row(writer, values, sampling)
        if self.layout.strips_head_tags(part):
            row["senses.tags"] = strip_head_arg_tags(row)
        if self.layout.derives_head_name(part):
            actual = row.get(HEAD_NAME_COLUMN, "")
            if actual != predict_head_name(row, head_name_summary()):
                writer = self.files.sidecar_writer(
                    stack,
                    self.head_name_exceptions,
                    location,
                    (HEAD_NAME_EXCEPTIONS_TABLE, HEAD_NAME_EXCEPTIONS_COLUMNS),
                )
                values = (str(record_row), actual)
                self.files.write_row(writer, values, sampling)

    def write_long_etymology(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[int, dict[str, str], tuple[EtymologyNode, ...]],
        sampling: tuple[bool, str],
    ) -> list[DeferredCells]:
        """Stream the templates which the node table does not hold.

        Return the listed ones, which the caller moves aside.
        """
        items: list[DeferredCells] = []
        part = location[0]
        record_row, row, nodes = payload
        if not self.layout.moves_etymology(part):
            return items
        etymon = next(
            (n.template_name for n in nodes if n.template_index == 0), ""
        )
        templates = [
            (
                cells,
                template_reason(cells)
                if self.layout.listed is not None
                else ("", ""),
            )
            for cells in long_etymology_cells(row, etymon)
        ]
        if (
            self.layout.listed is not None
            and sum(not reason for _, (reason, _) in templates) > 1
        ):
            many = (MULTIPLE_TEMPLATES_REASON, "record_row")
            templates = [
                (cells, hit if hit[0] else many) for cells, hit in templates
            ]
        for cells, (reason, column) in templates:
            if reason:
                # The reader would rebuild the omitted template.
                if etymon and cells[0] == "0":
                    msg = f"A deferred template has nodes: {record_row}"
                    raise ValueError(msg)
                items.append(
                    DeferredCells(
                        ETYMOLOGY_TEMPLATES_TABLE, cells, reason, column
                    )
                )
                continue
            writer = self.files.sidecar_writer(
                stack,
                self.long_etymology,
                location,
                (ETYMOLOGY_TEMPLATES_TABLE, ETYMOLOGY_LONG_COLUMNS),
            )
            values = (str(record_row), *cells)
            self.files.write_row(writer, values, sampling)
        return items

    def write_alternatives(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> list[DeferredCells]:
        """Stream the forms outside the columns to a long table.

        Return the listed ones, which the caller moves aside.
        """
        part = location[0]
        record_row, row = record
        if not (
            self.layout.is_paradigm(part)
            or (
                self.files.source == KAIKKI_EN_SOURCE
                and part == INFLECTED_PART
            )
        ):
            return []
        if not (cells := alternative_cells(row, part)):
            return []
        if self.layout.listed is not None:
            reason, column = alternative_reason(
                cells, self.alternatives_key(part)
            )
            if reason:
                return [
                    DeferredCells(ALTERNATIVES_TABLE, cell, reason, column)
                    for cell in cells
                ]
        writer = self.files.sidecar_writer(
            stack,
            self.alternatives,
            location,
            (
                ALTERNATIVES_TABLE,
                (self.alternatives_key(part), *ALTERNATIVE_COLUMNS),
            ),
        )
        for form, tags in cells:
            values = (str(record_row), form, tags)
            self.files.write_row(writer, values, sampling)
        return []

    @staticmethod
    def alternatives_key(part: str) -> str:
        """Return the row-key column of an alternatives table."""
        return "record_row" if part == PARADIGM_PART else "inflected_row"

    def apply_paradigm_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach the paradigm rule and the alternatives table."""
        if self.layout.is_paradigm(part):
            summary[PARADIGM_KEY] = paradigm_summary()
        if self.layout.strips_head_tags(part):
            summary[HEAD_ARG_TAGS_KEY] = {
                arg: sorted(tags) for arg, tags in HEAD_ARG1_TAGS.items()
            }
        if self.layout.derives_inflection(part):
            rule = inflection_template_summary()
            if exc_writer := self.inflection_exceptions.get(part):
                exc = exc_writer.summary(self.files.root)
                exc["columns"] = list(INFLECTION_EXCEPTIONS_COLUMNS)
                exc["json_columns"] = [INFLECTION_TEMPLATE_COLUMN]
                rule["exceptions_file"] = exc
            summary[INFLECTION_TEMPLATE_KEY] = rule
        if self.layout.moves_etymology(part):
            entry = etymology_templates_summary()
            if long_writer := self.long_etymology.get(part):
                entry |= long_writer.summary(self.files.root)
                entry["columns"] = list(ETYMOLOGY_LONG_COLUMNS)
                entry["json_columns"] = list(ETYMOLOGY_LONG_COLUMNS[2:])
            summary[ETYMOLOGY_TEMPLATES_KEY] = entry
        if writer := self.alternatives.get(part):
            key = self.alternatives_key(part)
            entry = writer.summary(self.files.root)
            entry["columns"] = [key, *ALTERNATIVE_COLUMNS]
            entry["json_columns"] = list(ALTERNATIVE_COLUMNS)
            entry["key_column"] = key
            entry["restored_columns"] = (
                list(FORM_COLUMNS)
                if self.layout.is_paradigm(part)
                else ["forms.form", "forms.source", "forms.tags"]
            )
            summary[ALTERNATIVES_KEY] = entry
        self.apply_head_name_metadata(summary, part)

    def apply_head_name_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach the rules of the left out names and forms."""
        if not self.layout.derives_head_name(part):
            return
        rule = head_name_summary()
        if exc_writer := self.head_name_exceptions.get(part):
            exc = exc_writer.summary(self.files.root)
            exc["columns"] = list(HEAD_NAME_EXCEPTIONS_COLUMNS)
            exc["json_columns"] = [HEAD_NAME_COLUMN]
            rule["exceptions_file"] = exc
        summary[HEAD_NAME_KEY] = rule
