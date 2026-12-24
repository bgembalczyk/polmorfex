"""Registrations of ``sgjp``."""

from functools import partial

from polmorfex.core.constants import MORFEUSZ_COLUMNS
from polmorfex.pipeline.conditional_defaults import (
    CONDITIONAL_DEFAULTS,
    ConditionalDefault,
)
from polmorfex.pipeline.constants import SAMPLE_FIELDS
from polmorfex.pipeline.derived_rows import (
    DERIVED_ROWS,
    BaseRule,
    DerivedFamily,
    DerivedRow,
    DerivedRowsSpec,
)
from polmorfex.pipeline.form_cleanup import (
    DICTIONARY_COLUMNS,
    DictionaryColumnSpec,
)
from polmorfex.pipeline.normalized_words.adapters import morfeusz
from polmorfex.pipeline.normalized_words.functions import adapt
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
from polmorfex.pipeline.singleton_lists.constants import CONSTANT_COLUMNS
from polmorfex.pipeline.word_extraction.native import native_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules.sgjp.reader import SgjpReader

SAMPLE_FIELDS.register(
    "sgjp",
    ("form",),
)

ADAPTERS.register(
    "sgjp",
    partial(adapt, adapter=morfeusz, once=False),
)

HEADERLESS.register(
    "sgjp",
    MORFEUSZ_COLUMNS,
)

SOURCE_READERS.register(
    "sgjp",
    partial(native_words, fields=("form",)),
)

READERS_BY_ID.register(
    "sgjp",
    SgjpReader,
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
            plain_text=True,
        ),
    ),
)

# Every negated form is ``nie`` and the affirmative form.
NEGATION = DerivedFamily(
    name="negation",
    derived_pattern=r".+:neg",
    rules=(BaseRule(r"(.+):aff", (DerivedRow(r"\1:neg", prefix="nie"),)),),
    strict=True,
)

DERIVED_ROWS.register(
    "sgjp",
    DerivedRowsSpec(
        form_column="form",
        tag_column="tag",
        key_column="lemma",
        families=(NEGATION,),
    ),
)

# Only nouns have a name category; pronouns such as ``kto`` have none.
CONDITIONAL_DEFAULTS.register(
    "sgjp",
    (
        ConditionalDefault(
            column="name_category",
            from_column="tag",
            classes=("subst", "depr"),
            default="nazwa_pospolita",
        ),
    ),
)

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
