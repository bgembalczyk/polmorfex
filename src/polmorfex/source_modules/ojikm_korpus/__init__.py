"""Registrations of ``ojikm_korpus``."""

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
from polmorfex.source_modules.ojikm_korpus.fetcher import fetch_ojikm_korpus
from polmorfex.source_modules.ojikm_korpus.reader import OjikmKorpusReader
from polmorfex.sources.local_fetchers.dataclasses import LocalFetcher
from polmorfex.sources.local_fetchers.registry import LOCAL_FETCHERS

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

READERS_BY_ID.register(
    "ojikm_korpus",
    OjikmKorpusReader,
)

LOCAL_FETCHERS.register(
    "ojikm_korpus",
    {
        "units.jsonl": LocalFetcher(build=fetch_ojikm_korpus, ratchet=True),
    },
)
