"""Registrations of ``mtg_sociolect_wojcik``."""

from functools import partial

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.normalized_words.adapters import mtg
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.pipeline.word_extraction.slang import mtg as slang_mtg

SPECS_BY_ID.register(
    "mtg_sociolect_wojcik",
    SourceSpec.of("mtg_sociolect_wojcik"),
)

DISABLED_BY_DEFAULT.register("mtg_sociolect_wojcik")

ADAPTERS.register(
    "mtg_sociolect_wojcik",
    partial(adapt, adapter=mtg),
)

SOURCE_READERS.register(
    "mtg_sociolect_wojcik",
    slang_mtg,
)
