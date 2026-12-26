"""Registrations of the ``nkjp1m`` source."""

from functools import partial

from polmorfex.core.source_flags.constants import SPECS_BY_ID
from polmorfex.core.source_flags.source_spec import SourceSpec
from polmorfex.pipeline.constants import SAMPLE_TOKEN_COLUMNS
from polmorfex.pipeline.form_cleanup import (
    DICTIONARY_COLUMNS,
    DictionaryColumnSpec,
)
from polmorfex.pipeline.lifted_tables.lift import Lift
from polmorfex.pipeline.lifted_tables.registry import LIFTS
from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.raw_sources.constants import SPLIT_SOURCES
from polmorfex.pipeline.sample_words import RECORD_WORDS
from polmorfex.pipeline.singleton_lists.constants import (
    COMPACT_BOOL_COLUMNS,
    CONSTANT_COLUMNS,
    MAPPED_COLUMNS,
    UNQUOTED_JSON_COLUMNS,
)
from polmorfex.pipeline.singleton_lists.dataclasses import DerivedPrefixSpec
from polmorfex.pipeline.singleton_lists.registry import DERIVED_PREFIX_COLUMNS
from polmorfex.pipeline.source_words.dropped_columns import DROPPED_COLUMNS
from polmorfex.pipeline.source_words.registry import TOKEN_ROWS
from polmorfex.pipeline.token_cells import TOKEN_CELLS
from polmorfex.pipeline.token_rows import TokenRows
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.source_modules.nkjp1m.adapter import nkjp
from polmorfex.source_modules.nkjp1m.extractor import nkjp as native_nkjp
from polmorfex.source_modules.nkjp1m.lemmas import NkjpLemmas
from polmorfex.source_modules.nkjp1m.sample_words import nkjp_words

SPECS_BY_ID.register(
    "nkjp1m",
    SourceSpec.of("nkjp1m"),
)

SAMPLE_TOKEN_COLUMNS.register(
    "nkjp1m",
    "tokens",
)

DICTIONARY_COLUMNS.register(
    "nkjp1m",
    (
        DictionaryColumnSpec(
            column="tags",
            table_name="tags_schemas",
            key_column="tag_id",
            value_column="tags",
            json_encoded=False,
        ),
    ),
)

LIFTS.register(
    "nkjp1m",
    Lift(
        frozenset({"nkjp_ids", "nkjp_par", "nkjp_sent", "nkjp_text", "split"})
    ),
)

SPLIT_SOURCES.register("nkjp1m")

CONSTANT_COLUMNS.register(
    "nkjp1m",
    {"dataset": "nkjp1m"},
)

MAPPED_COLUMNS.register(
    "nkjp1m",
    {"cposes": "poses"},
)

COMPACT_BOOL_COLUMNS.register(
    "nkjp1m",
    ("nps",),
)

UNQUOTED_JSON_COLUMNS.register(
    "nkjp1m",
    ("tokens", "lemmas", "tags"),
)

DERIVED_PREFIX_COLUMNS.register(
    "nkjp1m",
    {"poses": DerivedPrefixSpec("tags", ":")},
)

TOKEN_ROWS.register(
    "nkjp1m",
    TokenRows(
        ("cposes", "lemmas", "nps", "poses", "tags", "tokens"),
        shared=("dataset",),
        numbered=False,
        starts=True,
    ),
)

RECORD_WORDS.register("nkjp1m", nkjp_words)

DROPPED_COLUMNS.register(
    "nkjp1m",
    {
        "records": {"sentence_start": "", "lemmas": "", "nps": ""},
    },
)

TOKEN_CELLS.register("nkjp1m", NkjpLemmas())

ADAPTERS.register(
    "nkjp1m",
    partial(Row.adapt, adapter=nkjp, once=False),
)

SOURCE_READERS.register(
    "nkjp1m",
    native_nkjp,
)
