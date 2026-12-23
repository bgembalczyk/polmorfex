"""Registrations of ``klauze_dog_names``."""

from functools import partial

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.enums import Capability
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.word_extraction.native import native_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules.klauze_dog_names.adapter import dog
from polmorfex.source_modules.klauze_dog_names.reader import (
    KlauzeDogNamesReader,
)
from polmorfex.sources.local_fetchers.dataclasses import LocalFetcher
from polmorfex.sources.local_fetchers.pdf_extractors import (
    fetch_klauze_names_tsv,
)
from polmorfex.sources.local_fetchers.registry import LOCAL_FETCHERS

SPECS_BY_ID.register(
    "klauze_dog_names",
    SourceSpec.of("klauze_dog_names", Capability.RELATIONS),
)

DISABLED_BY_DEFAULT.register("klauze_dog_names")

SAMPLE_FIELDS.register(
    "klauze_dog_names",
    ("derivative", "gloss"),
)

ADAPTERS.register(
    "klauze_dog_names",
    partial(adapt, adapter=dog),
)

SOURCE_READERS.register(
    "klauze_dog_names",
    partial(native_words, fields=("derivative", "gloss")),
)

READERS_BY_ID.register(
    "klauze_dog_names",
    KlauzeDogNamesReader,
)

LOCAL_FETCHERS.register(
    "klauze_dog_names",
    {
        "names.tsv": LocalFetcher(build=fetch_klauze_names_tsv, ratchet=False),
    },
)
