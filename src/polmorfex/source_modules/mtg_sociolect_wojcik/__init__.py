"""Registrations of ``mtg_sociolect_wojcik``."""

from functools import partial

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.raw_sources.hooks import TEXT_EXPORTERS
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules.mtg_sociolect_wojcik.adapter import mtg
from polmorfex.source_modules.mtg_sociolect_wojcik.extractor import (
    mtg as slang_mtg,
)
from polmorfex.source_modules.mtg_sociolect_wojcik.raw_export import (
    export_mtg_dictionary,
)
from polmorfex.source_modules.mtg_sociolect_wojcik.reader import (
    MtgSociolectWojcikReader,
)
from polmorfex.sources.local_fetchers.dataclasses import LocalFetcher
from polmorfex.sources.local_fetchers.pdf_extractors import (
    fetch_mtg_slownik_txt,
)
from polmorfex.sources.local_fetchers.registry import LOCAL_FETCHERS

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

READERS_BY_ID.register(
    "mtg_sociolect_wojcik",
    MtgSociolectWojcikReader,
)

LOCAL_FETCHERS.register(
    "mtg_sociolect_wojcik",
    {
        "slownik.txt": LocalFetcher(
            build=fetch_mtg_slownik_txt, ratchet=False
        ),
    },
)

TEXT_EXPORTERS.register("mtg_sociolect_wojcik", export_mtg_dictionary)
