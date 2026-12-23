"""Registrations of ``it_english_borrowings``."""

from functools import partial

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.enums import Capability
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.word_extraction.native import native_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules.it_english_borrowings.adapter import borrowings
from polmorfex.source_modules.it_english_borrowings.reader import (
    ItEnglishBorrowingsReader,
)

SPECS_BY_ID.register(
    "it_english_borrowings",
    SourceSpec.of("it_english_borrowings", Capability.RELATIONS),
)

DISABLED_BY_DEFAULT.register("it_english_borrowings")

SAMPLE_FIELDS.register(
    "it_english_borrowings",
    ("english", "polonized", "polish_equivalent"),
)

ADAPTERS.register(
    "it_english_borrowings",
    borrowings,
)

SOURCE_READERS.register(
    "it_english_borrowings",
    partial(
        native_words,
        fields=("english", "polonized", "polish_equivalent"),
        lists=("english", "polonized", "polish_equivalent"),
    ),
)

READERS_BY_ID.register(
    "it_english_borrowings",
    ItEnglishBorrowingsReader,
)
