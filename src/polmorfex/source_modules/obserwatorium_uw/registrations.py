"""Registrations of the ``obserwatorium_uw`` source."""

from functools import partial

from polmorfex.core.source_flags.constants import SPECS_BY_ID
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.form_cleanup import (
    DICTIONARY_COLUMNS,
    DictionaryColumnSpec,
)
from polmorfex.pipeline.lifted_tables.lift import Lift
from polmorfex.pipeline.lifted_tables.registry import LIFTS
from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.sense_id import EXTRA_SPLIT_IDS, SplitIdSpec
from polmorfex.pipeline.singleton_lists.constants import (
    CONSTANT_COLUMNS,
    DEDUPLICATE_ROWS,
    REQUIRED_COLUMNS,
    SINGLETON_LISTS,
    SPARSE_COLUMNS,
    UNWRAPPED_LABELLED,
)
from polmorfex.pipeline.singleton_lists.registry import TABLE_SPLITS
from polmorfex.pipeline.singleton_lists.table_split import TableSplit
from polmorfex.pipeline.source_words.dropped_columns import DROPPED_COLUMNS
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.pipeline.source_words.table_writers.column_layout import (
    COLUMN_LAYOUTS,
)
from polmorfex.pipeline.table_cleanup import (
    RECORD_SIDECARS,
    SIDE_TABLE_MERGERS,
    TABLE_CLEANERS,
)
from polmorfex.pipeline.text_cleanup import TEXT_CLEANUP_SPECS, TextCleanupSpec
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.source_modules.obserwatorium_uw.adapter import uw
from polmorfex.source_modules.obserwatorium_uw.cleanup import (
    HOMONYM,
    UW_SOURCE,
    UwMerger,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.cleaner import UwCleaner
from polmorfex.source_modules.obserwatorium_uw.cleanup.column_layout import (
    UwColumnLayout,
)
from polmorfex.source_modules.obserwatorium_uw.cleanup.constants import (
    OPTIONAL_COLUMNS,
)
from polmorfex.source_modules.obserwatorium_uw.constants import (
    OBSERVATORIUM_LABELS,
    OBSERVATORIUM_SENSE_LABELS,
    OBSERVATORIUM_SKIP,
)
from polmorfex.source_modules.obserwatorium_uw.uw_sidecars import (
    UwSidecars,
)

SAMPLE_FIELDS.register(
    "obserwatorium_uw",
    ("headword",),
)

DICTIONARY_COLUMNS.register(
    "obserwatorium_uw",
    (
        DictionaryColumnSpec(
            column="tags.label",
            table_name="tags_labels",
            key_column="label_id",
            value_column="label",
            element_wise=True,
            sort_element_ids=True,
            share_with_splits=True,
        ),
    ),
)

LIFTS.register(
    "obserwatorium_uw",
    Lift(
        frozenset({"id", "lookup_url", "url", "headword_source"}),
        {
            "senses": ("tags", "fields"),
            "senses.fields": ("label", "text", "html"),
            "senses.tags": ("label",),
            "tags": ("label",),
        },
        skip={"fields": OBSERVATORIUM_SKIP},
        labelled={"fields": OBSERVATORIUM_LABELS},
        depths={"senses.fields": 2, "senses.tags": 2},
    ),
)

SINGLETON_LISTS.register(
    "obserwatorium_uw",
    (
        "senses.fields.label",
        "senses.fields.text",
        "senses.fields.html",
        "senses.tags.label",
    ),
)

SPARSE_COLUMNS.register(
    "obserwatorium_uw",
    (
        "fields.Wymowa.html",
        "fields.Warianty.text",
        "fields.Warianty.html",
        (
            "fields.Informacja o przyczynie umieszczenia jednostki "
            "w słowniku.text"
        ),
        (
            "fields.Informacja o przyczynie umieszczenia jednostki "
            "w słowniku.html"
        ),
        "fields.Informacja gramatyczna.text",
        "fields.Informacja gramatyczna.html",
        "fields.Informacja o wartościowaniu.html",
        "fields.Informacja o typie kontaktu.html",
        "fields.Informacja frazeologiczna.text",
        "fields.Informacja frazeologiczna.html",
        "fields.Informacja o wartości ekspresywnej jednostki.text",
        "fields.Informacja o wartości ekspresywnej jednostki.html",
        "fields.Kolokacje.html",
        "fields.Przykłady użycia.html",
        "senses.fields.Informacja gramatyczna.text",
        "senses.fields.Informacja gramatyczna.html",
        "senses.fields.Wymowa.text",
        "senses.fields.Wymowa.html",
        "senses.fields.Kolokacje.text",
        "senses.fields.Kolokacje.html",
        "senses.tags.label",
    ),
)

REQUIRED_COLUMNS.register(
    "obserwatorium_uw",
    ("headword", "tags.label"),
)

CONSTANT_COLUMNS.register(
    "obserwatorium_uw",
    {"dataset": "obserwatorium_uw"},
)

DEDUPLICATE_ROWS.register("obserwatorium_uw")

TABLE_CLEANERS.register("obserwatorium_uw", UwCleaner.from_records)

COLUMN_LAYOUTS.register("obserwatorium_uw", UwColumnLayout)

RECORD_SIDECARS.register("obserwatorium_uw", UwSidecars)

SIDE_TABLE_MERGERS.register("obserwatorium_uw", UwMerger)

UNWRAPPED_LABELLED.register(
    "obserwatorium_uw",
    {
        "senses.fields": OBSERVATORIUM_SENSE_LABELS,
    },
)

TABLE_SPLITS.register(
    "obserwatorium_uw",
    (
        TableSplit(
            table_name="redirects",
            required_column="fields.Odsyłacze.text",
            empty_columns=(
                "fields.Informacja o pochodzeniu jednostki.text",
                "fields.Informacje pozajęzykowe.text",
                "fields.Informacja o rodzimości/obcości jednostki.text",
                "fields.Informacja słowotwórcza.text",
                "senses.fields.Definicja.text",
                "senses.fields.Przykłady użycia.text",
                "senses.fields.Odsyłacze.text",
                "senses.fields.Warianty.text",
            ),
            column_order=(
                "headword",
                "fields.Odsyłacze.text",
                "fields.Informacje dodatkowe.text",
                "tags.label",
            ),
        ),
    ),
)

TEXT_CLEANUP_SPECS.register(
    "obserwatorium_uw",
    TextCleanupSpec(
        strip_zero_width=True,
        normalize_newlines=True,
    ),
)

SPECS_BY_ID.register(
    "obserwatorium_uw",
    SourceSpec.of("obserwatorium_uw"),
)

EXTRA_SPLIT_IDS.register(
    "obserwatorium_uw",
    {
        "headword": SplitIdSpec(
            all_parts=("headword", "homonym"),
            stored_parts=("headword", "homonym"),
            constants={},
            derived={},
            separator=" ",
            pattern=HOMONYM,
            optional_parts=("homonym",),
        ),
    },
)

DROPPED_COLUMNS.register(
    UW_SOURCE,
    {
        "records": dict.fromkeys((*OPTIONAL_COLUMNS, "homonym"), ""),
        "redirects": {"homonym": "", "target_homonym": ""},
        "references": {"target_homonym": "", "target_sense": ""},
    },
)

ADAPTERS.register(
    "obserwatorium_uw",
    partial(Row.adapt, adapter=uw),
)

SOURCE_READERS.register(
    "obserwatorium_uw",
    partial(
        RawSource.native_words,
        fields=("headword",),
        tables=("records", "redirects"),
    ),
)
