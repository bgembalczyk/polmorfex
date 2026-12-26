"""Registrations of the ``wiktionary_prefixes`` source."""

from functools import partial

from polmorfex.core.source_flags.constants import SPECS_BY_ID
from polmorfex.core.source_flags.enums import Capability
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.item_deferral import ITEM_DEFERRAL_SPECS
from polmorfex.pipeline.lifted_tables.lift import Lift
from polmorfex.pipeline.lifted_tables.registry import LIFTS
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.singleton_lists.constants import CONSTANT_COLUMNS
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.pipeline.text_cleanup import (
    TEXT_CLEANUP_SPECS,
    WIKTIONARY_PLACEHOLDER_COLS,
    TextCleanupSpec,
)
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.source_modules._families.wiktionary_affixes.adapter import (
    affixes,
)
from polmorfex.source_modules.wiktionary_prefixes.broken_items import (
    BROKEN_ITEMS,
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
        ellipsis_columns=("meaning_pl",),
        indent_columns=("meaning_pl",),
    ),
)

ITEM_DEFERRAL_SPECS.register(
    "wiktionary_prefixes",
    BROKEN_ITEMS,
)

SOURCE_READERS.register(
    "wiktionary_prefixes",
    partial(
        RawSource.native_words,
        fields=("prefix", "variants", "examples"),
        lists=("variants", "examples"),
    ),
)
