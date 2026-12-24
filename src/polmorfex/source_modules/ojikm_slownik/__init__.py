"""Registrations of ``ojikm_slownik``."""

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
from polmorfex.source_modules._families.slang_dictionaries.adapter import slang
from polmorfex.source_modules.ojikm_slownik.fetcher import fetch_ojikm_slownik
from polmorfex.source_modules.ojikm_slownik.reader import OjikmSlownikReader
from polmorfex.sources.local_fetchers.dataclasses import LocalFetcher
from polmorfex.sources.local_fetchers.registry import LOCAL_FETCHERS

SPECS_BY_ID.register(
    "ojikm_slownik",
    SourceSpec.of("ojikm_slownik"),
)

DISABLED_BY_DEFAULT.register("ojikm_slownik")

SAMPLE_FIELDS.register(
    "ojikm_slownik",
    ("headword",),
)

ADAPTERS.register(
    "ojikm_slownik",
    partial(adapt, adapter=slang),
)

SOURCE_READERS.register(
    "ojikm_slownik",
    partial(native_words, fields=("headword",)),
)

READERS_BY_ID.register(
    "ojikm_slownik",
    OjikmSlownikReader,
)

LOCAL_FETCHERS.register(
    "ojikm_slownik",
    {
        "entries.jsonl": LocalFetcher(build=fetch_ojikm_slownik, ratchet=True),
    },
)
