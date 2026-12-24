"""Registrations of ``wiktionary_suffixes``."""

from functools import partial

from polmorfex.core.source_flags.constants import SPECS_BY_ID
from polmorfex.core.source_flags.enums import Capability
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.lifted_tables.lift import Lift
from polmorfex.pipeline.lifted_tables.registry import LIFTS
from polmorfex.pipeline.normalized_words.adapters import affixes
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.singleton_lists.constants import CONSTANT_COLUMNS
from polmorfex.pipeline.singleton_lists.dataclasses import TableSplit
from polmorfex.pipeline.singleton_lists.registry import TABLE_SPLITS
from polmorfex.pipeline.text_cleanup import (
    TEXT_CLEANUP_SPECS,
    WIKTIONARY_PLACEHOLDER_COLS,
    TextCleanupSpec,
)
from polmorfex.pipeline.word_extraction.native import native_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules.wiktionary_suffixes.corrections import (
    CORRECTIONS,
)
from polmorfex.source_modules.wiktionary_suffixes.reader import (
    WiktionarySuffixesReader,
)

SPECS_BY_ID.register(
    "wiktionary_suffixes",
    SourceSpec.of(
        "wiktionary_suffixes",
        Capability.AFFIX_LISTS,
    ),
)

SAMPLE_FIELDS.register(
    "wiktionary_suffixes",
    ("suffix", "variants", "examples"),
)

LIFTS.register(
    "wiktionary_suffixes",
    Lift(frozenset({"revid_en", "revid_pl"})),
)

ADAPTERS.register(
    "wiktionary_suffixes",
    partial(affixes, kind="suffix"),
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
        leading_ellipsis_columns=("meaning_pl",),
        correction_key="suffix",
        corrections=CORRECTIONS,
        noted_prefixes=(
            ("etymology_pl", "< (1.2) ", "broken_ety_1_2"),
            ("etymology_pl", "łac -ārius -āri!um", "broken_ety_arium"),
        ),
    ),
)

SOURCE_READERS.register(
    "wiktionary_suffixes",
    partial(
        native_words,
        fields=("suffix", "variants", "examples"),
        tables=("records", "suffix_forms"),
        lists=("variants", "examples"),
    ),
)

READERS_BY_ID.register(
    "wiktionary_suffixes",
    WiktionarySuffixesReader,
)
