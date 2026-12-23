"""Registrations of ``sgjp``."""

from functools import partial

from polmorfex.core.constants import MORFEUSZ_COLUMNS
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.normalized_words.adapters import morfeusz
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.raw_sources.constants import HEADERLESS
from polmorfex.pipeline.raw_sources.hooks import TABULAR_RULES, TabularRules
from polmorfex.pipeline.word_extraction.native import native_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.lexical import SgjpReader
from polmorfex.readers.registry import READERS_BY_ID

SAMPLE_FIELDS.register(
    "sgjp",
    ("form",),
)

ADAPTERS.register(
    "sgjp",
    partial(adapt, adapter=morfeusz, once=False),
)

HEADERLESS.register(
    "sgjp",
    MORFEUSZ_COLUMNS,
)

SOURCE_READERS.register(
    "sgjp",
    partial(native_words, fields=("form",)),
)

READERS_BY_ID.register(
    "sgjp",
    SgjpReader,
)

TABULAR_RULES.register("sgjp", TabularRules(morfeusz=True))
