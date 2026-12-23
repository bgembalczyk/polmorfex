"""Registrations of ``ojikm_korpus``."""

from functools import partial

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.normalized_words.adapters import token
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.word_extraction.native import token_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS

SPECS_BY_ID.register(
    "ojikm_korpus",
    SourceSpec.of("ojikm_korpus"),
)

DISABLED_BY_DEFAULT.register("ojikm_korpus")

ADAPTERS.register(
    "ojikm_korpus",
    partial(adapt, adapter=token, once=False),
)

SOURCE_READERS.register(
    "ojikm_korpus",
    partial(token_words, field="context", json_cells=True),
)
