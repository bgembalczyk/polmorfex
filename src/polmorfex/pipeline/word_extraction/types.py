"""Type aliases of the ``word_extraction`` stage."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

    from polmorfex.pipeline.source_words.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.word_table import WordTable

# A source extractor fills one native word table from one raw source.
type Extractor = Callable[[RawSource, WordTable], None]
