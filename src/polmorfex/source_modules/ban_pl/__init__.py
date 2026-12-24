"""Registrations of ``ban_pl``."""

from functools import partial

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.raw_sources.hooks import ZIP_EXPORTERS
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules._families.token_corpora.adapter import token
from polmorfex.source_modules._families.token_corpora.extractor import (
    token_words,
)
from polmorfex.source_modules.ban_pl.raw_export import export_ban_pl_archive
from polmorfex.source_modules.ban_pl.reader import BanPlReader

# Openly licensed, but its manifest forbids committing any of
# its text: offensive posts, anonymized only partly.
SPECS_BY_ID.register(
    "ban_pl",
    SourceSpec.of("ban_pl", sampled=False),
)

DISABLED_BY_DEFAULT.register("ban_pl")

ADAPTERS.register(
    "ban_pl",
    partial(adapt, adapter=token, once=False),
)

SOURCE_READERS.register(
    "ban_pl",
    partial(token_words, field="Text", json_cells=False),
)

READERS_BY_ID.register(
    "ban_pl",
    BanPlReader,
)

ZIP_EXPORTERS.register("ban_pl", export_ban_pl_archive)
