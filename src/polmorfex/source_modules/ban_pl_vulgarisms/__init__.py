"""Registrations of ``ban_pl_vulgarisms``."""

from functools import partial

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.word_extraction.native import native_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules.ban_pl_vulgarisms.adapter import vulgar
from polmorfex.source_modules.ban_pl_vulgarisms.reader import (
    BanPlVulgarismsReader,
)

SPECS_BY_ID.register(
    "ban_pl_vulgarisms",
    SourceSpec.of("ban_pl_vulgarisms"),
)

DISABLED_BY_DEFAULT.register("ban_pl_vulgarisms")

ADAPTERS.register(
    "ban_pl_vulgarisms",
    partial(adapt, adapter=vulgar),
)

SOURCE_READERS.register(
    "ban_pl_vulgarisms",
    partial(native_words, fields=("text",), tables=("lines",)),
)

READERS_BY_ID.register(
    "ban_pl_vulgarisms",
    BanPlVulgarismsReader,
)
