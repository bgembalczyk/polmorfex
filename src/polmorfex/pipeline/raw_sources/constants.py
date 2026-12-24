"""Constants of the ``raw_sources`` stage."""

from polmorfex.core.source_registry import (
    SourceRegistry,
    SourceSet,
)

LEXICON_DEPTH = 2
LEXICON_RECORD_DEPTH = 3
MORFEUSZ_REQUIRED_COLUMNS = 2
HEADERLESS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "HEADERLESS",
    {},
)
# Sources whose files are the splits of one dataset: they are exported
# as a single table with a ``split`` column.
SPLIT_SOURCES: SourceSet = SourceSet("SPLIT_SOURCES", set())

__all__ = [
    "HEADERLESS",
    "LEXICON_DEPTH",
    "LEXICON_RECORD_DEPTH",
    "MORFEUSZ_REQUIRED_COLUMNS",
    "SPLIT_SOURCES",
]
