"""Row compaction and lexeme sidecars of one Stage 00b table."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.row_compaction import LEXEMES_KEY, ROW_COMPACTION_KEY
from polmorfex.pipeline.sample_words import in_sample

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter
    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


@dataclass(slots=True)
class CompactedRows:
    """Lexeme sidecar writers and compaction metadata of one table."""

    files: TableFiles
    layout: ColumnLayout
    lexemes: dict[str, TableTsvWriter] = field(default_factory=dict)

    def compact_row(
        self, stack: ExitStack, location: tuple[str, Path], row: dict[str, str]
    ) -> dict[str, str] | None:
        """Return the stored form of ``row``, or None if left out.

        Its lexeme is written if this is the first row that has it.
        """
        if self.layout.row_compactor is None:
            return row
        compacted = self.layout.row_compactor.compact(row)
        if compacted is None:
            return None
        if lexeme := self.layout.row_compactor.intern_lexeme(compacted):
            rule = self.layout.row_compactor.rules.lexemes
            writer = self.files.sidecar_writer(
                stack,
                self.lexemes,
                location,
                (rule.name, (rule.key_column, *rule.columns)),
            )
            lemma = lexeme[1]
            self.files.write_row(writer, lexeme, (in_sample([lemma]), lemma))
        return compacted

    def apply_compaction_metadata(
        self, summary: dict[str, Any], part: str
    ) -> None:
        """Attach the rules of the row compactor and its lexemes."""
        if self.layout.row_compactor is None:
            return
        rule = self.layout.row_compactor.rules.lexemes
        summary[ROW_COMPACTION_KEY] = {
            **self.layout.row_compactor.summary(),
            LEXEMES_KEY: {
                **self.lexemes[part].summary(self.files.root),
                "columns": [rule.key_column, *rule.columns],
                "json_columns": [],
                "key_column": rule.key_column,
                "source_columns": self.layout.active_columns,
            },
        }
