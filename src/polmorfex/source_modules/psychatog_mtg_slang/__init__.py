"""Registrations of ``psychatog_mtg_slang``."""

from functools import partial

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.raw_sources.hooks import PARAGRAPH_ONLY
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules.psychatog_mtg_slang.adapter import psych
from polmorfex.source_modules.psychatog_mtg_slang.extractor import (
    psych as slang_psych,
)
from polmorfex.source_modules.psychatog_mtg_slang.reader import (
    PsychatogMtgSlangReader,
)

SPECS_BY_ID.register(
    "psychatog_mtg_slang",
    SourceSpec.of("psychatog_mtg_slang"),
)

DISABLED_BY_DEFAULT.register("psychatog_mtg_slang")

ADAPTERS.register(
    "psychatog_mtg_slang",
    partial(adapt, adapter=psych, once=False),
)

SOURCE_READERS.register(
    "psychatog_mtg_slang",
    slang_psych,
)

READERS_BY_ID.register(
    "psychatog_mtg_slang",
    PsychatogMtgSlangReader,
)

PARAGRAPH_ONLY.register("psychatog_mtg_slang")
