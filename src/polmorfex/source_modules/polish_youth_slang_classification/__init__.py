"""Registrations of ``polish_youth_slang_classification``."""

from functools import partial

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.raw_sources.constants import SPLIT_SOURCES
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.pipeline.word_extraction.slang import youth as slang_youth
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules.polish_youth_slang_classification import (
    adapter,
)
from polmorfex.source_modules.polish_youth_slang_classification.reader import (
    PolishYouthSlangReader,
)

SPECS_BY_ID.register(
    "polish_youth_slang_classification",
    SourceSpec.of("polish_youth_slang_classification"),
)

DISABLED_BY_DEFAULT.register("polish_youth_slang_classification")

ADAPTERS.register(
    "polish_youth_slang_classification",
    partial(adapt, adapter=adapter.youth, once=False),
)

SPLIT_SOURCES.register("polish_youth_slang_classification")

SOURCE_READERS.register(
    "polish_youth_slang_classification",
    slang_youth,
)

READERS_BY_ID.register(
    "polish_youth_slang_classification",
    PolishYouthSlangReader,
)
