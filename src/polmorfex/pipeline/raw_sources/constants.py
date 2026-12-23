"""Constants of the ``raw_sources`` stage."""

from polmorfex.core.constants import MORFEUSZ_COLUMNS, UNISEGMENTS_COLUMNS
from polmorfex.core.source_flags.registry import (
    SourceRegistry,
    SourceSet,
)

LEXICON_DEPTH = 2
LEXICON_RECORD_DEPTH = 3
MORFEUSZ_REQUIRED_COLUMNS = 2
HEADERLESS = SourceRegistry(
    "HEADERLESS",
    {
        "morphynet": (
            "source_word",
            "target_word",
            "source_pos",
            "target_pos",
            "morpheme",
            "affix_type",
        ),
        "unisegments_metamorphosis": UNISEGMENTS_COLUMNS,
        "sgjp": MORFEUSZ_COLUMNS,
        "polimorf": MORFEUSZ_COLUMNS,
    },
)
# Sources whose files are the splits of one dataset: they are exported
# as a single table with a ``split`` column.
SPLIT_SOURCES: SourceSet = SourceSet(
    "SPLIT_SOURCES", {"nkjp1m", "polish_youth_slang_classification"}
)
