"""Registrations of ``wiktionary_prefixes``."""

from functools import partial

from polmorfex.core.source_flags.constants import SPECS_BY_ID
from polmorfex.core.source_flags.enums import Capability
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.item_deferral import ITEM_DEFERRAL_SPECS
from polmorfex.pipeline.lifted_tables.lift import Lift
from polmorfex.pipeline.lifted_tables.registry import LIFTS
from polmorfex.pipeline.normalized_words.adapters import affixes
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.singleton_lists.constants import CONSTANT_COLUMNS
from polmorfex.pipeline.text_cleanup import (
    TEXT_CLEANUP_SPECS,
    WIKTIONARY_PLACEHOLDER_COLS,
    TextCleanupSpec,
)
from polmorfex.pipeline.word_extraction.native import native_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules.wiktionary_prefixes.broken_items import (
    BROKEN_ITEMS,
)
from polmorfex.source_modules.wiktionary_prefixes.reader import (
    WiktionaryPrefixesReader,
)

SPECS_BY_ID.register(
    "wiktionary_prefixes",
    SourceSpec.of(
        "wiktionary_prefixes",
        Capability.AFFIX_LISTS,
    ),
)

SAMPLE_FIELDS.register(
    "wiktionary_prefixes",
    ("prefix", "variants", "examples"),
)

LIFTS.register(
    "wiktionary_prefixes",
    Lift(frozenset({"revid_en", "revid_pl"})),
)

ADAPTERS.register(
    "wiktionary_prefixes",
    partial(affixes, kind="prefix"),
)

CONSTANT_COLUMNS.register(
    "wiktionary_prefixes",
    {"dataset": "wiktionary_prefixes"},
)

TEXT_CLEANUP_SPECS.register(
    "wiktionary_prefixes",
    TextCleanupSpec(
        placeholder="-",
        placeholder_columns=WIKTIONARY_PLACEHOLDER_COLS,
        leading_ellipsis_columns=("meaning_pl",),
    ),
)

ITEM_DEFERRAL_SPECS.register(
    "wiktionary_prefixes",
    BROKEN_ITEMS,
)

SOURCE_READERS.register(
    "wiktionary_prefixes",
    partial(
        native_words,
        fields=("prefix", "variants", "examples"),
        lists=("variants", "examples"),
    ),
)

READERS_BY_ID.register(
    "wiktionary_prefixes",
    WiktionaryPrefixesReader,
)
