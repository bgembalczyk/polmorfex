"""Registrations of the ``wiktionary_suffixes`` source."""

from functools import partial

from polmorfex.core.source_flags.constants import SPECS_BY_ID
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.item_deferral import ITEM_DEFERRAL_SPECS
from polmorfex.pipeline.lifted_tables.lift import Lift
from polmorfex.pipeline.lifted_tables.registry import LIFTS
from polmorfex.pipeline.listed_deferral import (
    LISTED_CONDITIONS,
    Condition,
)
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.singleton_lists.constants import CONSTANT_COLUMNS
from polmorfex.pipeline.singleton_lists.registry import TABLE_SPLITS
from polmorfex.pipeline.singleton_lists.table_split import TableSplit
from polmorfex.pipeline.source_words.dropped_columns import (
    AFFIX_DROPPED,
    DROPPED_COLUMNS,
)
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
from polmorfex.source_modules.wiktionary_suffixes.broken_items import (
    BROKEN_ITEMS,
)
from polmorfex.source_modules.wiktionary_suffixes.corrections import (
    CORRECTIONS,
)

SPECS_BY_ID.register(
    "wiktionary_suffixes",
    SourceSpec.of("wiktionary_suffixes"),
)

SAMPLE_FIELDS.register(
    "wiktionary_suffixes",
    ("suffix", "variants", "examples"),
)

LIFTS.register(
    "wiktionary_suffixes",
    Lift(frozenset({"revid_en", "revid_pl"})),
)

CONSTANT_COLUMNS.register(
    "wiktionary_suffixes",
    {"dataset": "wiktionary_suffixes"},
)

TABLE_SPLITS.register(
    "wiktionary_suffixes",
    (
        TableSplit(
            table_name="suffix_forms",
            required_column="suffix",
            empty_columns=(
                "variants",
                "meaning_pl",
                "source_languages",
                "etymology_pl",
                "examples",
            ),
            exact_values=(
                ("kind", "suffix_form"),
                ("sources", "en"),
            ),
            constant_columns=(
                ("kind", "suffix_form"),
                ("sources", "en"),
            ),
            column_order=("suffix", "meaning_en"),
        ),
    ),
)

TEXT_CLEANUP_SPECS.register(
    "wiktionary_suffixes",
    TextCleanupSpec(
        placeholder="-",
        placeholder_columns=WIKTIONARY_PLACEHOLDER_COLS,
        ellipsis_columns=("meaning_pl",),
        correction_key="suffix",
        corrections=CORRECTIONS,
    ),
)

ITEM_DEFERRAL_SPECS.register(
    "wiktionary_suffixes",
    BROKEN_ITEMS,
)

LISTED_CONDITIONS.register(
    "wiktionary_suffixes",
    (
        Condition("affix_with_variants", "variants"),
        Condition("repeated_meaning_en", "meaning_en", "repeated"),
        Condition("missing_meaning_en", "meaning_en", "empty"),
        Condition("affix_with_meaning_pl", "meaning_pl"),
        Condition("affix_with_etymology_pl", "etymology_pl"),
    ),
)

DROPPED_COLUMNS.register("wiktionary_suffixes", {"records": AFFIX_DROPPED})

ADAPTERS.register(
    "wiktionary_suffixes",
    partial(affixes, kind="suffix"),
)

SOURCE_READERS.register(
    "wiktionary_suffixes",
    partial(
        RawSource.native_words,
        fields=("suffix", "variants", "examples"),
        tables=("records", "suffix_forms"),
        lists=("variants", "examples"),
    ),
)
