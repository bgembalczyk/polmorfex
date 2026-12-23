"""Registrations of ``morphynet``."""

from functools import partial

from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.raw_sources.constants import HEADERLESS
from polmorfex.pipeline.word_extraction.native import native_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules.morphynet.adapter import morphynet
from polmorfex.source_modules.morphynet.reader import MorphyNetReader

SAMPLE_FIELDS.register(
    "morphynet",
    ("source_word", "target_word"),
)

ADAPTERS.register(
    "morphynet",
    morphynet,
)

HEADERLESS.register(
    "morphynet",
    (
        "source_word",
        "target_word",
        "source_pos",
        "target_pos",
        "morpheme",
        "affix_type",
    ),
)

SOURCE_READERS.register(
    "morphynet",
    partial(native_words, fields=("source_word", "target_word")),
)

READERS_BY_ID.register(
    "morphynet",
    MorphyNetReader,
)
