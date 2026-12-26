"""Registrations of the ``morphynet`` source."""

from functools import partial

from polmorfex.core.source_flags.constants import SPECS_BY_ID
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.raw_sources.constants import HEADERLESS
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.source_modules.morphynet.adapter import morphynet

SPECS_BY_ID.register(
    "morphynet",
    SourceSpec.of("morphynet"),
)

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
    partial(RawSource.native_words, fields=("source_word", "target_word")),
)
