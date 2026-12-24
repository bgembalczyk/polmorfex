"""Registrations of ``sgjp``."""

from functools import partial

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
from polmorfex.pipeline.shared_cells import SHARED_CELLS, SharedCells
from polmorfex.pipeline.singleton_lists.constants import CONSTANT_COLUMNS
from polmorfex.pipeline.word_extraction.native import native_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules._families.morfeusz.adapter import morfeusz
from polmorfex.source_modules._families.morfeusz.constants import (
    MORFEUSZ_COLUMNS,
)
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
            json_encoded=False,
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

# The first group of each pattern is the number and the second the
# gender; the third is the aspect. Base forms that take no personal
# ending are marked ``nagl``, and those that need one ``agl``.
ASPECT = r"(perf|imperf|imperf\.perf)"
STEM = rf"praet:(sg|pl):([^:]+):{ASPECT}(?::nagl)?"
STEM_SG = rf"praet:(sg):([^:]+):{ASPECT}(?::nagl)?"
STEM_PL = rf"praet:(pl):([^:]+):{ASPECT}(?::nagl)?"
AGL_MASC = rf"praet:(sg):(m1\.m2\.m3):{ASPECT}(?::agl)?"
AGL_OTHER = rf"praet:(sg):(f|n):{ASPECT}(?::agl)?"
AGL_PL = rf"praet:(pl):([^:]+):{ASPECT}(?::agl)?"


def past_rule(pattern: str, *endings: tuple[str, str, str]) -> BaseRule:
    """Return the rule for ``(class, person, ending)`` of a stem."""
    return BaseRule(
        pattern,
        tuple(
            DerivedRow(rf"{pos}:\1:\2:{person}:\3", suffix=ending)
            for pos, person, ending in endings
        ),
    )


# The personal past and conditional forms are the base form of the past
# tense and an ending.
PERSONAL_PAST = DerivedFamily(
    name="personal_past",
    derived_pattern=r"(?:praet|cond):[^:]+:[^:]+:(?:pri|sec|ter):.+",
    rules=(
        past_rule(STEM, ("praet", "ter", ""), ("cond", "ter", "by")),
        past_rule(STEM_SG, ("cond", "pri", "bym"), ("cond", "sec", "byś")),
        past_rule(
            STEM_PL, ("cond", "pri", "byśmy"), ("cond", "sec", "byście")
        ),
        past_rule(AGL_MASC, ("praet", "pri", "em"), ("praet", "sec", "eś")),
        past_rule(AGL_OTHER, ("praet", "pri", "m"), ("praet", "sec", "ś")),
        past_rule(AGL_PL, ("praet", "pri", "śmy"), ("praet", "sec", "ście")),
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
        key_column="lexeme_id",
        columns=("lemma", "homonym", "name_category", "qualifier"),
        word_column="lemma",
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
