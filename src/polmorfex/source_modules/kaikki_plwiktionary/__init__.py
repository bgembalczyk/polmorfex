"""Registrations of ``kaikki_plwiktionary``."""

from functools import partial

from polmorfex.core.source_flags.constants import SPECS_BY_ID
from polmorfex.core.source_flags.enums import Capability
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.form_cleanup import (
    COMPANION_TABLES,
    DEDUPLICATED_LISTS,
    DERIVED_FORMS_SENSE_INDEX_RULES,
    DICTIONARY_COLUMNS,
    CompanionTableSpec,
    DictionaryColumnSpec,
    FormsSenseIndexRule,
)
from polmorfex.pipeline.lifted_tables.lift import Lift
from polmorfex.pipeline.lifted_tables.registry import LIFTS
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.pl_cleanup import PL_CLEANUP_SOURCES
from polmorfex.pipeline.related_cleanup import RELATED_CLEANUP_SOURCES
from polmorfex.pipeline.sense_id import SENSE_ID_CONSTANTS
from polmorfex.pipeline.singleton_lists.constants import (
    CONSTANT_COLUMNS,
    EMPTY_LIST_COLUMNS,
    EMPTY_NULL_COLUMNS,
    FILTERED_VALUES,
    MAPPED_COLUMNS,
    REQUIRED_COLUMNS,
    SINGLETON_LIST_DEPTHS,
    SINGLETON_LISTS,
    SPARSE_COLUMNS,
    UNIFORM_LISTS,
)
from polmorfex.pipeline.singleton_lists.dataclasses import (
    CompactSenseIndexSpec,
    ShapeConstantSpec,
)
from polmorfex.pipeline.singleton_lists.registry import (
    COMPACT_SENSE_INDEX,
    SHAPE_CONSTANT_COLUMNS,
)
from polmorfex.pipeline.word_extraction.kaikki import kaikki as kaikki_
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.lexical.constants import PL_LISTS
from polmorfex.source_modules._families.kaikki.adapter import kaikki
from polmorfex.source_modules.kaikki_plwiktionary.constants import (
    KAIKKI_PL_ADMIN_CATEGORIES,
    KAIKKI_PL_CONSTANT_COLUMNS,
    KAIKKI_PL_DEPTHS,
    KAIKKI_PL_DROP,
    KAIKKI_PL_LISTS,
    KAIKKI_PL_REQUIRED_COLUMNS,
    KAIKKI_PL_SKIP,
    KAIKKI_PL_SPARSE_COLUMNS,
)

SPECS_BY_ID.register(
    "kaikki_plwiktionary",
    SourceSpec.of(
        "kaikki_plwiktionary",
        Capability.DICTIONARY,
        Capability.RELATIONS,
    ),
)

SAMPLE_FIELDS.register(
    "kaikki_plwiktionary",
    ("word",),
)

DICTIONARY_COLUMNS.register(
    "kaikki_plwiktionary",
    (
        DictionaryColumnSpec(
            column="forms.form",
            table_name="forms_endings",
            key_column="pattern_id",
            value_column="pattern",
        ),
        DictionaryColumnSpec(
            column="pos_title",
            table_name="pos_titles",
            key_column="pos_title_id",
        ),
        DictionaryColumnSpec(
            column="forms.tags",
            table_name="forms_tags_schemas",
            dedup_slot_tags=True,
        ),
        DictionaryColumnSpec(
            column="forms.recipe",
            table_name="forms_recipes",
            key_column="recipe_id",
            value_column="recipe",
        ),
        DictionaryColumnSpec(
            column="gloss_label",
            table_name="gloss_labels",
            key_column="label_id",
            value_column="label",
        ),
        DictionaryColumnSpec(
            column="tags",
            table_name="tags_schemas",
        ),
        DictionaryColumnSpec(
            column="senses.tags",
            table_name="senses_tags_schemas",
        ),
        DictionaryColumnSpec(
            column="senses.topics",
            table_name="senses_topics_schemas",
        ),
    ),
)

DEDUPLICATED_LISTS.register(
    "kaikki_plwiktionary",
    {
        "etymology_links": ("etymology_links",),
        "forms": ("forms.form", "forms.tags", "forms.sense_index"),
        "related": (
            "related.word",
            "related.sense_index",
            "related.tags",
        ),
    },
)

COMPANION_TABLES.register(
    "kaikki_plwiktionary",
    (
        CompanionTableSpec(
            table_name="records_categories",
            columns=("senses.categories.name",),
            key_column="record_row",
            default_value="",
            always_record=True,
            long_format_column="category",
        ),
    ),
)

DERIVED_FORMS_SENSE_INDEX_RULES.register(
    "kaikki_plwiktionary",
    FormsSenseIndexRule(),
)

LIFTS.register(
    "kaikki_plwiktionary",
    Lift(
        KAIKKI_PL_DROP,
        KAIKKI_PL_LISTS.kept_keys(KAIKKI_PL_SKIP, KAIKKI_PL_DROP),
        skip=KAIKKI_PL_SKIP,
        depths=KAIKKI_PL_DEPTHS,
    ),
)

ADAPTERS.register(
    "kaikki_plwiktionary",
    partial(kaikki, form_source="declension", lists=PL_LISTS),
)

PL_CLEANUP_SOURCES.register("kaikki_plwiktionary")

RELATED_CLEANUP_SOURCES.register("kaikki_plwiktionary")

SENSE_ID_CONSTANTS.register(
    "kaikki_plwiktionary",
    {
        "senses.id.edition": "pl",
        "senses.id.lang": "pl",
    },
)

SINGLETON_LISTS.register(
    "kaikki_plwiktionary",
    (
        "etymology_texts",
        "senses.glosses",
        "senses.sense_index",
        "senses.id",
        "senses.topics",
        "senses.tags",
        "senses.categories.name",
        "senses.categories.kind",
        "senses.categories.source",
    ),
)

SINGLETON_LIST_DEPTHS.register(
    "kaikki_plwiktionary",
    {
        "senses.glosses": 2,
    },
)

SPARSE_COLUMNS.register(
    "kaikki_plwiktionary",
    KAIKKI_PL_SPARSE_COLUMNS,
)

REQUIRED_COLUMNS.register(
    "kaikki_plwiktionary",
    KAIKKI_PL_REQUIRED_COLUMNS,
)

CONSTANT_COLUMNS.register(
    "kaikki_plwiktionary",
    KAIKKI_PL_CONSTANT_COLUMNS,
)

MAPPED_COLUMNS.register(
    "kaikki_plwiktionary",
    {"pos": "pos_title"},
)

FILTERED_VALUES.register(
    "kaikki_plwiktionary",
    {
        "senses.categories.name": KAIKKI_PL_ADMIN_CATEGORIES,
    },
)

UNIFORM_LISTS.register(
    "kaikki_plwiktionary",
    ("forms.sense_index",),
)

EMPTY_NULL_COLUMNS.register(
    "kaikki_plwiktionary",
    (
        "senses.topics",
        "senses.tags",
        "senses.categories.name",
        "forms.sense_index",
    ),
)

EMPTY_LIST_COLUMNS.register(
    "kaikki_plwiktionary",
    ("senses.categories.name",),
)

COMPACT_SENSE_INDEX.register(
    "kaikki_plwiktionary",
    CompactSenseIndexSpec(),
)

SHAPE_CONSTANT_COLUMNS.register(
    "kaikki_plwiktionary",
    {
        "senses.categories.kind": ShapeConstantSpec(
            template_column="senses.categories.name",
            leaf_value="other",
        ),
        "senses.categories.source": ShapeConstantSpec(
            template_column="senses.categories.name",
            leaf_value="w",
        ),
    },
)

SOURCE_READERS.register(
    "kaikki_plwiktionary",
    kaikki_,
)
