"""The Stage 00b extractor of ``nkjp1m``."""

import json
from typing import TYPE_CHECKING

from polmorfex.pipeline.constants import (
    TOKEN_INDEX_COLUMN,
    TOKEN_RECORD_COLUMN,
)
from polmorfex.pipeline.word_extraction.native import native_names

if TYPE_CHECKING:
    from polmorfex.pipeline.word_extraction.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.word_table import WordTable


def nkjp(source: RawSource, out: WordTable) -> None:
    """Export the tokens of the NKJP1M sentences, a row each."""
    columns = tuple(
        name
        for name in source.columns("records")
        if name not in {"tokens", TOKEN_RECORD_COLUMN, TOKEN_INDEX_COLUMN}
    )
    out.start((TOKEN_INDEX_COLUMN, *native_names(columns)))
    for record in source.records("records"):
        if record.cells[TOKEN_INDEX_COLUMN]:
            out.write(
                json.loads(record.cells["tokens"]),
                record,
                "tokens",
                (
                    record.cells[TOKEN_INDEX_COLUMN],
                    *record.values_for(columns),
                ),
            )
