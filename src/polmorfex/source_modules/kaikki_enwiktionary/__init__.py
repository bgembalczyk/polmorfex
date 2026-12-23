"""Registrations of ``kaikki_enwiktionary``."""

from functools import partial

from polmorfex.core.source_flags.constants import SPECS_BY_ID
from polmorfex.core.source_flags.enums import Capability
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.etymology_cleanup import ETYMOLOGY_CLEANUP_SOURCES
from polmorfex.pipeline.form_cleanup import (
    COMPANION_TABLES,
    DEDUPLICATED_LISTS,
    DERIVED_FORMS_SOURCE_RULES,
    DICTIONARY_COLUMNS,
    FORM_DEFERRAL_RULES,
    HELPER_ETYMOLOGY_TEMPLATES,
    TEMPLATE_FILTERS,
    CompanionTableSpec,
    DictionaryColumnSpec,
    FormDeferralRule,
    FormsSourceRule,
    TemplateFilterRule,
)
from polmorfex.pipeline.form_headers import FORM_HEADER_RULES, FormHeaderRule
from polmorfex.pipeline.inflected_cleanup import (
    DERIVED_HEAD_RULES,
    HEAD_ARGS2_EXCEPTION_TABLE,
    DerivedHeadRule,
)
from polmorfex.pipeline.lifted_tables.functions import kept_keys
from polmorfex.pipeline.lifted_tables.kaikki_keys import (
    KAIKKI_EN_ADMIN_CATEGORIES,
    KAIKKI_EN_ADMIN_CATEGORY_PATTERNS,
    KAIKKI_EN_DEPTHS,
    KAIKKI_EN_DROP,
    KAIKKI_EN_HEAD_TEMPLATE_ARGS,
    KAIKKI_EN_INFLECTION_TEMPLATE_ARGS,
    KAIKKI_EN_LEMMA_ONLY_COLUMNS,
    KAIKKI_EN_LISTS,
    KAIKKI_EN_REQUIRED_COLUMNS,
    KAIKKI_EN_SKIP,
    KAIKKI_EN_SPARSE_COLUMNS,
)
from polmorfex.pipeline.lifted_tables.lift import Lift
from polmorfex.pipeline.lifted_tables.registry import LIFTS
from polmorfex.pipeline.normalized_words.adapters import kaikki
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.sense_id import (
    EXTRA_SPLIT_IDS,
    INFLECTION_TEMPLATE_NAME_COLUMN,
    INFLECTION_TEMPLATE_NAME_CONSTANTS,
    INFLECTION_TEMPLATE_NAME_OPTIONAL,
    INFLECTION_TEMPLATE_NAME_PARTS,
    INFLECTION_TEMPLATE_NAME_RE,
    INFLECTION_TEMPLATE_NAME_STORED,
    SENSE_ID_CONSTANTS,
    SplitIdSpec,
)
from polmorfex.pipeline.singleton_lists.constants import (
    CONSTANT_COLUMNS,
    EMPTY_NULL_COLUMNS,
    FILTERED_VALUE_PATTERNS,
    FILTERED_VALUES,
    REQUIRED_COLUMNS,
    SELF_FORM_OF_CHECKS,
    SINGLETON_LIST_DEPTHS,
    SINGLETON_LISTS,
    SPARSE_COLUMNS,
    UNIFORM_LISTS,
    UNWRAPPED_OBJECTS,
)
from polmorfex.pipeline.singleton_lists.dataclasses import TableSplit
from polmorfex.pipeline.singleton_lists.registry import TABLE_SPLITS
from polmorfex.pipeline.word_extraction.kaikki import kaikki as kaikki_
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules.kaikki_enwiktionary.reader import (
    KaikkiEnWiktionaryReader,
)

SPECS_BY_ID.register(
    "kaikki_enwiktionary",
    SourceSpec.of(
        "kaikki_enwiktionary",
        Capability.DICTIONARY,
        Capability.RELATIONS,
    ),
)

SAMPLE_FIELDS.register(
    "kaikki_enwiktionary",
    ("word",),
)

ETYMOLOGY_CLEANUP_SOURCES.register("kaikki_enwiktionary")

FORM_DEFERRAL_RULES.register(
    "kaikki_enwiktionary",
    FormDeferralRule(
        table_name="forms",
        defer_tag="error-unrecognized-form",
    ),
)

DICTIONARY_COLUMNS.register(
    "kaikki_enwiktionary",
    (
        DictionaryColumnSpec(
            column="forms.tags",
            table_name="forms_tags_schemas",
        ),
        DictionaryColumnSpec(
            column="senses.tags",
            table_name="records_tags_schemas",
        ),
        DictionaryColumnSpec(
            column="senses.tags",
            table_name="inflected_forms_tags_schemas",
            table_part="inflected_forms",
            implicit_tag="form-of",
            sorted_list=True,
        ),
        DictionaryColumnSpec(
            column="forms.tags",
            table_name="declinable_forms_forms_tags_schemas",
            table_part="declinable_forms",
        ),
        DictionaryColumnSpec(
            column="senses.tags",
            table_name="declinable_forms_tags_schemas",
            table_part="declinable_forms",
            implicit_tag="form-of",
            sorted_list=True,
        ),
    ),
)

DEDUPLICATED_LISTS.register(
    "kaikki_enwiktionary",
    {
        "etymology_templates": (
            "etymology_templates.name",
            "etymology_templates.args.1",
            "etymology_templates.args.2",
            "etymology_templates.args.3",
        ),
        "etymology_links": ("etymology_links",),
        "senses.categories": ("senses.categories.name",),
    },
)

TEMPLATE_FILTERS.register(
    "kaikki_enwiktionary",
    (
        TemplateFilterRule(
            group="etymology_templates",
            name_column="etymology_templates.name",
            columns=(
                "etymology_templates.name",
                "etymology_templates.args.1",
                "etymology_templates.args.2",
                "etymology_templates.args.3",
            ),
            excluded_names=HELPER_ETYMOLOGY_TEMPLATES,
        ),
    ),
)

COMPANION_TABLES.register(
    "kaikki_enwiktionary",
    (
        CompanionTableSpec(
            table_name="records_categories",
            columns=("senses.categories.name",),
            key_column="record_row",
            default_value="[]",
            always_record=True,
            long_format_column="category",
        ),
        CompanionTableSpec(
            table_name="inflected_forms_categories",
            columns=("senses.categories.name",),
            table_part="inflected_forms",
            key_column="inflected_row",
            default_value="[]",
            always_record=True,
            long_format_column="category",
        ),
        CompanionTableSpec(
            table_name="declinable_forms_categories",
            columns=("senses.categories.name",),
            table_part="declinable_forms",
            key_column="record_row",
            default_value="[]",
            always_record=True,
            long_format_column="category",
        ),
    ),
)

DERIVED_FORMS_SOURCE_RULES.register(
    "kaikki_enwiktionary",
    FormsSourceRule(),
)

FORM_HEADER_RULES.register(
    "kaikki_enwiktionary",
    FormHeaderRule(),
)

DERIVED_HEAD_RULES.register(
    "kaikki_enwiktionary",
    (
        DerivedHeadRule(
            table_part="inflected_forms",
            exceptions_table=HEAD_ARGS2_EXCEPTION_TABLE,
            key_column="inflected_row",
        ),
        DerivedHeadRule(
            table_part="declinable_forms",
            exceptions_table="declinable_forms_head_args2_exceptions",
            key_column="record_row",
        ),
    ),
)

LIFTS.register(
    "kaikki_enwiktionary",
    Lift(
        KAIKKI_EN_DROP,
        kept_keys(KAIKKI_EN_LISTS, KAIKKI_EN_SKIP, KAIKKI_EN_DROP),
        skip=KAIKKI_EN_SKIP,
        depths=KAIKKI_EN_DEPTHS,
    ),
)

ADAPTERS.register(
    "kaikki_enwiktionary",
    partial(kaikki, reader=KaikkiEnWiktionaryReader),
)

SENSE_ID_CONSTANTS.register(
    "kaikki_enwiktionary",
    {
        "senses.id.edition": "en",
        "senses.id.lang": "pl",
    },
)

SINGLETON_LISTS.register(
    "kaikki_enwiktionary",
    (
        "head_templates.name",
        "head_templates.args",
        "inflection_templates.name",
        "inflection_templates.args",
        "senses.tags",
        "senses.id",
        "senses.categories.name",
        "senses.form_of.word",
    ),
)

SINGLETON_LIST_DEPTHS.register(
    "kaikki_enwiktionary",
    {
        "senses.form_of.word": 2,
    },
)

SPARSE_COLUMNS.register(
    "kaikki_enwiktionary",
    KAIKKI_EN_SPARSE_COLUMNS,
)

REQUIRED_COLUMNS.register(
    "kaikki_enwiktionary",
    KAIKKI_EN_REQUIRED_COLUMNS,
)

CONSTANT_COLUMNS.register(
    "kaikki_enwiktionary",
    {"dataset": "kaikki_enwiktionary"},
)

SELF_FORM_OF_CHECKS.register(
    "kaikki_enwiktionary",
    ("word", "senses.form_of.word"),
)

FILTERED_VALUES.register(
    "kaikki_enwiktionary",
    {
        "senses.categories.name": KAIKKI_EN_ADMIN_CATEGORIES,
    },
)

FILTERED_VALUE_PATTERNS.register(
    "kaikki_enwiktionary",
    {
        "senses.categories.name": KAIKKI_EN_ADMIN_CATEGORY_PATTERNS,
    },
)

UNIFORM_LISTS.register(
    "kaikki_enwiktionary",
    ("forms.source",),
)

EMPTY_NULL_COLUMNS.register(
    "kaikki_enwiktionary",
    ("senses.form_of.word",),
)

UNWRAPPED_OBJECTS.register(
    "kaikki_enwiktionary",
    {
        "head_templates.args": KAIKKI_EN_HEAD_TEMPLATE_ARGS,
        "inflection_templates.args": KAIKKI_EN_INFLECTION_TEMPLATE_ARGS,
    },
)

TABLE_SPLITS.register(
    "kaikki_enwiktionary",
    (
        TableSplit(
            table_name="inflected_forms",
            required_column="senses.form_of.word",
            empty_columns=KAIKKI_EN_LEMMA_ONLY_COLUMNS,
            constant_columns=(("dataset", "kaikki_enwiktionary"),),
            column_order=(
                "word",
                "pos",
                "senses.form_of.word",
                "senses.tags",
                "senses.id",
            ),
        ),
        TableSplit(
            table_name="declinable_forms",
            required_column="senses.form_of.word",
            exact_values=(("inflection_templates.name", '"pl-adecl"'),),
            constant_columns=(("inflection_templates.name", '"pl-adecl"'),),
            column_order=(
                "word",
                "pos",
                "senses.form_of.word",
                "senses.tags",
                "senses.id",
                "forms.form",
                "forms.tags",
            ),
            defer_values=(("word", '"kopiący"'),),
            defer_non_null_columns=(
                "etymology_templates.name",
                "etymology_templates.args.1",
                "etymology_templates.args.2",
                "etymology_templates.args.3",
                "etymology_links",
            ),
        ),
    ),
)

SOURCE_READERS.register(
    "kaikki_enwiktionary",
    kaikki_,
)

READERS_BY_ID.register(
    "kaikki_enwiktionary",
    KaikkiEnWiktionaryReader,
)

EXTRA_SPLIT_IDS.register(
    "kaikki_enwiktionary",
    {
        INFLECTION_TEMPLATE_NAME_COLUMN: SplitIdSpec(
            all_parts=INFLECTION_TEMPLATE_NAME_PARTS,
            stored_parts=INFLECTION_TEMPLATE_NAME_STORED,
            constants=dict(INFLECTION_TEMPLATE_NAME_CONSTANTS),
            derived={},
            pattern=INFLECTION_TEMPLATE_NAME_RE,
            optional_parts=INFLECTION_TEMPLATE_NAME_OPTIONAL,
        ),
    },
)
