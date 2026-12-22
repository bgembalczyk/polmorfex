"""Collect every word of every source with its merged metadata.

Workers gather ``word -> {(column, value)}`` per input and spill it
into buckets by word; each bucket is then merged and sorted on its own,
so memory stays bounded. Values of open-licensed sources are merged a
second time on their own: only they reach the committed sample.
"""

from polmorfex.pipeline.words.constants import (
    DICTIONARIES,
    FLUSH_WORDS,
    SET_COLUMNS,
    SOURCE_COLUMNS,
    WORD_COLUMNS,
)
from polmorfex.pipeline.words.dataclasses import WordsOptions, WordsResult
from polmorfex.pipeline.words.functions import (
    casing,
    collect_words,
    counts_with_prefix,
    dump,
    merge_bucket,
    merge_buckets_and_write,
    merge_sources,
    record,
    record_batch_extras,
    render,
    spill,
    word_of,
    words_summary,
    write_removed_tables,
    write_table,
)
from polmorfex.pipeline.words.merged_words import MergedWords

__all__ = [
    "DICTIONARIES",
    "FLUSH_WORDS",
    "SET_COLUMNS",
    "SOURCE_COLUMNS",
    "WORD_COLUMNS",
    "MergedWords",
    "WordsOptions",
    "WordsResult",
    "casing",
    "collect_words",
    "counts_with_prefix",
    "dump",
    "merge_bucket",
    "merge_buckets_and_write",
    "merge_sources",
    "record",
    "record_batch_extras",
    "render",
    "spill",
    "word_of",
    "words_summary",
    "write_removed_tables",
    "write_table",
]
