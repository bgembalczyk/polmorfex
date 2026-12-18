"""Collect every word of every source with its merged metadata.

Workers gather ``word -> {(column, value)}`` per input and spill it
into buckets by word; each bucket is then merged and sorted on its own,
so memory stays bounded. Values of open-licensed sources are merged a
second time on their own: only they reach the committed sample.
"""

from polmorfex.pipeline.words.constants import (
    BUCKETS,
    DEFAULT_WORD_LIST_MODULUS,
    DICTIONARIES,
    FLUSH_WORDS,
    GLUED,
    INVISIBLE,
    PART_SEPARATOR,
    SET_COLUMNS,
    SOURCE_COLUMNS,
    WORD_COLUMNS,
)
from polmorfex.pipeline.words.functions import (
    bucket_of,
    casing,
    clean,
    clean_word,
    collect_words,
    counts_with_prefix,
    dump,
    merge_bucket,
    read_part_rows,
    record,
    render,
    spill,
    word_of,
    write_table,
)
from polmorfex.pipeline.words.options import (
    WordsOptions,
)
from polmorfex.pipeline.words.result import (
    WordsResult,
)
from polmorfex.pipeline.words.types import (
    Counts,
    Facts,
    Removed,
)

__all__ = [
    "BUCKETS",
    "DEFAULT_WORD_LIST_MODULUS",
    "DICTIONARIES",
    "FLUSH_WORDS",
    "GLUED",
    "INVISIBLE",
    "PART_SEPARATOR",
    "SET_COLUMNS",
    "SOURCE_COLUMNS",
    "WORD_COLUMNS",
    "Counts",
    "Facts",
    "Removed",
    "WordsOptions",
    "WordsResult",
    "bucket_of",
    "casing",
    "clean",
    "clean_word",
    "collect_words",
    "counts_with_prefix",
    "dump",
    "merge_bucket",
    "read_part_rows",
    "record",
    "render",
    "spill",
    "word_of",
    "write_table",
]
