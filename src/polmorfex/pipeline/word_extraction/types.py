"""Type aliases of the ``word_extraction`` stage."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

    from polmorfex.pipeline.lifted_tables.row import Row
    from polmorfex.pipeline.source_words.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.word_table import WordTable

# A source extractor fills one native word table from one raw source.
type Extractor = Callable[[RawSource, WordTable], None]

# Rows of one key column, grouped by the key value.
type ScatteredRows = dict[str, list[Row]]
