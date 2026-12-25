"""Deferred TSV writers and counters of one Stage 00b table."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.pipeline.singleton_lists import (
    DEFER_METADATA_COLUMNS,
    DEFERRED_DIRNAME,
)
from polmorfex.pipeline.source_words.table_tsv_writer import TableTsvWriter

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )


@dataclass(slots=True)
class DeferredRows:
    """Deferred TSV writers and counters for one Stage 00b table."""

    files: TableFiles
    columns: list[str]
    deferred: dict[str, TableTsvWriter] = field(default_factory=dict)
    deferred_by_reason: dict[str, dict[str, int]] = field(default_factory=dict)
    deferred_by_cols: dict[str, dict[str, int]] = field(default_factory=dict)

    def write(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        payload: tuple[dict[str, str], str, tuple[str, ...]],
        sampling: tuple[bool, str],
    ) -> None:
        """Write one deferred row with its reason and columns."""
        part, target = location
        processed, reason, defer_cols = payload
        sampled, word = sampling
        if part not in self.deferred:
            deferred_target = (
                self.files.root
                / DEFERRED_DIRNAME
                / target.relative_to(self.files.root)
            )
            self.deferred[part] = TableTsvWriter.open(
                stack,
                deferred_target,
                [*self.columns, *DEFER_METADATA_COLUMNS],
            )
        cols_text = ",".join(defer_cols)
        values = (
            *(processed[column] for column in self.columns),
            reason,
            cols_text,
        )
        writer = self.deferred[part]
        writer.write_public(
            values,
            self.files.public_row(writer, values),
            sampled=sampled,
            key=word,
        )
        reason_counts = self.deferred_by_reason.setdefault(part, {})
        reason_counts[reason] = reason_counts.get(reason, 0) + 1
        col_counts = self.deferred_by_cols.setdefault(part, {})
        col_counts[cols_text] = col_counts.get(cols_text, 0) + 1
