"""Registrations of the ``sgjp`` source."""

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
from polmorfex.pipeline.sense_id import (
    EXTRA_SPLIT_IDS,
    SGJP_LEMMA_COLUMN,
    SGJP_LEMMA_OPTIONAL,
    SGJP_LEMMA_PARTS,
    SGJP_LEMMA_RE,
    SGJP_LEMMA_SEPARATOR,
    SplitIdSpec,
)
from polmorfex.pipeline.shared_cells import SHARED_CELLS, SharedCells
from polmorfex.pipeline.singleton_lists.constants import CONSTANT_COLUMNS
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
    "sgjp",
    SourceSpec.of("sgjp"),
)

SAMPLE_FIELDS.register(
    "sgjp",
    ("form",),
)

HEADERLESS.register(
    "sgjp",
    MORFEUSZ_COLUMNS,
)

TABULAR_RULES.register("sgjp", TabularRules(morfeusz=True))

CONSTANT_COLUMNS.register("sgjp", {"dataset": "sgjp"})

DICTIONARY_COLUMNS.register(
    "sgjp",
    (
        DictionaryColumnSpec(
            column="tag",
            table_name="tags_schemas",
            key_column="tag_id",
            value_column="tag",
            json_encoded=False,
        ),
    ),
)

DERIVED_ROWS.register(
    "sgjp",
    DerivedRowsSpec(
        form_column="form",
        tag_column="tag",
        key_column="lemma",
        families=(NEGATION, PERSONAL_PAST),
    ),
)

# The qualifier may differ between the forms of one lemma and homonym.
SHARED_CELLS.register(
    "sgjp",
    SharedCells(
        table_name="lexemes",
        key_column="lexeme_row",
        columns=("lemma", "homonym", "name_category", "qualifier"),
        word_column="lemma",
    ),
)

CONDITIONAL_DEFAULTS.register("sgjp", (NAME_CATEGORY,))

EXTRA_SPLIT_IDS.register(
    "sgjp",
    {
        SGJP_LEMMA_COLUMN: SplitIdSpec(
            all_parts=SGJP_LEMMA_PARTS,
            stored_parts=SGJP_LEMMA_PARTS,
            constants={},
            derived={},
            separator=SGJP_LEMMA_SEPARATOR,
            pattern=SGJP_LEMMA_RE,
            optional_parts=SGJP_LEMMA_OPTIONAL,
            json_encoded=False,
        ),
    },
)

LISTED_CONDITIONS.register(
    "sgjp",
    (
        Condition("lemma_with_homonym", "homonym"),
        Condition("lexeme_with_name_category", "name_category"),
        Condition("lexeme_with_qualifier", "qualifier"),
    ),
)

DROPPED_COLUMNS.register(
    "sgjp",
    {
        "lexemes": {"homonym": "", "name_category": "", "qualifier": ""},
    },
)

ADAPTERS.register(
    "sgjp",
    partial(Row.adapt, adapter=morfeusz, once=False),
)

SOURCE_READERS.register(
    "sgjp",
    partial(RawSource.native_words, fields=("form",)),
)
