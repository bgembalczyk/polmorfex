"""Registrations of ``polimorf``."""

from functools import partial

from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.form_cleanup import (
    DICTIONARY_COLUMNS,
    DictionaryColumnSpec,
)
from polmorfex.pipeline.normalized_words.functions import adapt
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.raw_sources.constants import HEADERLESS
from polmorfex.pipeline.raw_sources.hooks import TABULAR_RULES, TabularRules
from polmorfex.pipeline.row_compaction import (
    ROW_COMPACTIONS,
    DefaultValue,
    DerivedRow,
    LexemeTable,
    RowCompaction,
)
from polmorfex.pipeline.singleton_lists.constants import (
    CONSTANT_COLUMNS,
    DEDUPLICATE_ROWS,
)
from polmorfex.pipeline.word_extraction.native import native_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.base.constants import COMMON_NAME
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules._families.morfeusz.adapter import morfeusz
from polmorfex.source_modules._families.morfeusz.constants import (
    MORFEUSZ_COLUMNS,
)
from polmorfex.source_modules.polimorf.reader import PolimorfReader

SAMPLE_FIELDS.register(
    "polimorf",
    ("form",),
)

ADAPTERS.register(
    "polimorf",
    partial(adapt, adapter=morfeusz, once=False),
)

HEADERLESS.register(
    "polimorf",
    MORFEUSZ_COLUMNS,
)

SOURCE_READERS.register(
    "polimorf",
    partial(native_words, fields=("form",)),
)

READERS_BY_ID.register(
    "polimorf",
    PolimorfReader,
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

ROW_COMPACTIONS.register(
    "polimorf",
    RowCompaction(
        default=DefaultValue(
            column="name_category",
            value=COMMON_NAME,
            tag_column="tag",
            tag_classes=("subst", "depr"),
        ),
        derived=DerivedRow(
            form_column="form",
            prefix="nie",
            tag_column="tag",
            base_suffix=":aff",
            derived_suffix=":neg",
        ),
        lexemes=LexemeTable(("lemma", "name_category", "qualifier")),
    ),
)

TABULAR_RULES.register("polimorf", TabularRules(morfeusz=True))
