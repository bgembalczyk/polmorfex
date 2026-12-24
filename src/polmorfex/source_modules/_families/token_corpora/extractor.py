"""Stage 00b words of a column of running text."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.word_extraction.cells import cell_value
from polmorfex.pipeline.word_extraction.native import native_names
from polmorfex.source_modules._families.token_corpora.constants import TOKEN

if TYPE_CHECKING:
    from polmorfex.pipeline.word_extraction.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.word_table import WordTable


def token_words(
    source: RawSource, out: WordTable, *, field: str, json_cells: bool
) -> None:
    """Export the tokens of the text in ``field``."""
    columns = tuple(
        name for name in source.columns("records") if name != field
    )
    out.start(("token_index", "start", "end", *native_names(columns)))
    for record in source.records("records"):
        text = cell_value(record.cells.get(field, ""), json_cell=json_cells)
        metadata = record.values_for(columns)
        for index, match in enumerate(TOKEN.finditer(text), start=1):
            out.write(
                match.group(),
                record,
                field,
                (str(index), str(match.start()), str(match.end()), *metadata),
            )
