"""Registrations of ``zabawa_english_loans``."""

from functools import partial

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.word_extraction.native import native_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules.zabawa_english_loans.adapter import zabawa
from polmorfex.source_modules.zabawa_english_loans.reader import (
    ZabawaEnglishLoansReader,
)

SPECS_BY_ID.register(
    "zabawa_english_loans",
    SourceSpec.of("zabawa_english_loans"),
)

DISABLED_BY_DEFAULT.register("zabawa_english_loans")

SAMPLE_FIELDS.register(
    "zabawa_english_loans",
    ("loan", "english_model"),
)

ADAPTERS.register(
    "zabawa_english_loans",
    partial(adapt, adapter=zabawa),
)

SOURCE_READERS.register(
    "zabawa_english_loans",
    partial(
        native_words,
        fields=("loan", "english_model"),
        lists=("loan", "english_model"),
    ),
)

READERS_BY_ID.register(
    "zabawa_english_loans",
    ZabawaEnglishLoansReader,
)
