"""Registrations of ``8tags``."""

from functools import partial

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules._families.token_corpora.adapter import token
from polmorfex.source_modules._families.token_corpora.extractor import (
    token_words,
)
from polmorfex.source_modules.eight_tags.reader import EightTagsReader

SPECS_BY_ID.register(
    "8tags",
    SourceSpec.of("8tags"),
)

DISABLED_BY_DEFAULT.register("8tags")

ADAPTERS.register(
    "8tags",
    partial(adapt, adapter=token, once=False),
)

SOURCE_READERS.register(
    "8tags",
    partial(token_words, field="sentence", json_cells=True),
)

READERS_BY_ID.register(
    "8tags",
    EightTagsReader,
)
