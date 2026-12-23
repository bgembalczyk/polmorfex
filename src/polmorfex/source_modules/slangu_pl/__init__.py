"""Registrations of ``slangu_pl``."""

from functools import partial

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.normalized_words.adapters import slang
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.word_extraction.native import native_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS

SPECS_BY_ID.register(
    "slangu_pl",
    SourceSpec.of("slangu_pl"),
)

DISABLED_BY_DEFAULT.register("slangu_pl")

SAMPLE_FIELDS.register(
    "slangu_pl",
    ("headword",),
)

ADAPTERS.register(
    "slangu_pl",
    partial(adapt, adapter=slang),
)

SOURCE_READERS.register(
    "slangu_pl",
    partial(native_words, fields=("headword",)),
)
