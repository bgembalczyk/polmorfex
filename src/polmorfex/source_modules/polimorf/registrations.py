"""Registrations of the ``polimorf`` source."""

from functools import partial

from polmorfex.core.source_flags.constants import SPECS_BY_ID
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.conditional_defaults import (
    CONDITIONAL_DEFAULTS,
)
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.derived_rows import (
    DERIVED_ROWS,
    DerivedRowsSpec,
)
from polmorfex.pipeline.form_cleanup import (
    DICTIONARY_COLUMNS,
    DictionaryColumnSpec,
)
from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.listed_deferral import (
    LISTED_CONDITIONS,
    Condition,
)
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.raw_sources.constants import HEADERLESS
from polmorfex.pipeline.raw_sources.hooks import TABULAR_RULES, TabularRules
from polmorfex.pipeline.shared_cells import SHARED_CELLS, SharedCells
from polmorfex.pipeline.singleton_lists.constants import (
    CONSTANT_COLUMNS,
    DEDUPLICATE_ROWS,
)
from polmorfex.pipeline.source_words.dropped_columns import DROPPED_COLUMNS
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.source_modules._families.morfeusz.adapter import morfeusz
from polmorfex.source_modules._families.morfeusz.compaction import (
    NAME_CATEGORY,
    NEGATION,
    PERSONAL_PAST,
)
from polmorfex.source_modules._families.morfeusz.constants import (
    MORFEUSZ_COLUMNS,
)

SPECS_BY_ID.register(
    "polimorf",
    SourceSpec.of("polimorf"),
)

SAMPLE_FIELDS.register(
    "polimorf",
    ("form",),
)

HEADERLESS.register(
    "polimorf",
    MORFEUSZ_COLUMNS,
)

CONSTANT_COLUMNS.register(
    "polimorf",
    {"dataset": "polimorf"},
)

DEDUPLICATE_ROWS.register("polimorf")

DICTIONARY_COLUMNS.register(
    "polimorf",
    (
        DictionaryColumnSpec(
            column="tag",
            table_name="tags_schemas",
            key_column="tag_id",
            json_encoded=False,
        ),
    ),
)

DERIVED_ROWS.register(
    "polimorf",
    DerivedRowsSpec(
        form_column="form",
        tag_column="tag",
        key_column="lemma",
        families=(NEGATION, PERSONAL_PAST),
    ),
)

# The qualifier may differ between the forms of one lemma.
SHARED_CELLS.register(
    "polimorf",
    SharedCells(
        table_name="lexemes",
        key_column="lexeme_row",
        columns=("lemma", "name_category", "qualifier"),
        word_column="lemma",
    ),
)

CONDITIONAL_DEFAULTS.register("polimorf", (NAME_CATEGORY,))

TABULAR_RULES.register("polimorf", TabularRules(morfeusz=True))

LISTED_CONDITIONS.register(
    "polimorf",
    (
        Condition("lexeme_with_name_category", "name_category"),
        Condition("lexeme_with_qualifier", "qualifier"),
    ),
)

DROPPED_COLUMNS.register(
    "polimorf",
    {"lexemes": {"name_category": "", "qualifier": ""}},
)

ADAPTERS.register(
    "polimorf",
    partial(Row.adapt, adapter=morfeusz, once=False),
)

SOURCE_READERS.register(
    "polimorf",
    partial(RawSource.native_words, fields=("form",)),
)
