"""Rows of the ``ccpl`` source."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.source_words.source_row import SourceRow
from polmorfex.source_modules.ccpl.cleanup.functions import (
    ccpl_sentence_contexts,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.pipeline.source_words.raw_source import RawSource
    from polmorfex.pipeline.source_words.reshape import Reshape


def iter_ccpl_rows(
    raw: RawSource,
    table: str,
    files: list[str],
    reshaped: Reshape,
) -> Iterator[SourceRow]:
    """Yield CCPL rows paired with sentence-level sequence context."""
    first = raw.files[files[0]][table]
    split = reshaped.splitter(first["path"])
    columns = reshaped.columns(first)
    for number, record in enumerate(raw.records_in(table, files), start=1):
        key = f"{record.file}\t{record.number}"
        sent_rows = list(reshaped.rows_for(record, number, split, columns))
        contexts = ccpl_sentence_contexts(sent_rows)
        for row, ctx in zip(sent_rows, contexts, strict=True):
            yield SourceRow(key, row, ctx)
