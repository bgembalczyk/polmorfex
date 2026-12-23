"""Constants of the pipeline stages."""

import re

from polmorfex.core.paths import (
    DERIV_SEGMENTATION_FILES,
)
from polmorfex.core.source_flags import SourceFlag
from polmorfex.core.source_flags.registry import (
    SourceRegistry,
)
from polmorfex.readers import InflectionMeta

ITEM_COLUMN = "lemma"

# Canonical stage names and their order; the single source of truth
# for every stage name used across the pipeline.
STAGES: tuple[str, ...] = (
    "00a",
    "00b",
    "00c",
    "01",
    "02",
    "03a",
    "03b",
    "03c",
    "03d",
    "04",
)

# Analysis-source identifiers of segmentation records
# (Stages 03b--03d), shared by the morph inventory producer and the
# morphology statistics classification.
ANALYSIS_PREFIX = "03b_prefix"
ANALYSIS_SUFFIX = "03b_suffix"
ANALYSIS_PREFIX_SUFFIX = "03b_prefix_suffix"
ANALYSIS_NO_CUT = "03b_no_cut"
ANALYSIS_COMPOUND = "03c_compound"
ANALYSIS_INFLECTION = "03d_inflection"
ANALYSIS_PROPER_INFLECTION = "03d_proper_inflection"
ANALYSIS_PROPAGATED_COMPOUND = "03d_propagated_compound"
ANALYSIS_PROPAGATED_PREFIX = "03d_propagated_prefix"
ANALYSIS_PROPAGATED_SUFFIX = "03d_propagated_suffix"
ANALYSIS_PROPAGATED_PREFIX_SUFFIX = "03d_propagated_prefix_suffix"

PREFIX_TABLE, SUFFIX_TABLE, PREFIX_SUFFIX_TABLE = DERIV_SEGMENTATION_FILES

COMPOUND_COLUMNS = ["word", "before", "chain", "after", "stems"]

# The number of buckets of the spill files of Stages 01 and 02.
BUCKETS = 64

# Separator between a table row and its public-source info in the
# temporary spill files of Stages 01 and 02.
PART_SEPARATOR = "\x1e"

# Relation partition constants
LEMMA_POS_FLAGS: tuple[tuple[InflectionMeta, str], ...] = (
    (InflectionMeta.LEMMA_POS_N, "N"),
    (InflectionMeta.LEMMA_POS_J, "J"),
    (InflectionMeta.LEMMA_POS_R, "R"),
    (InflectionMeta.LEMMA_POS_V, "V"),
)


NON_DICT_SOURCES = SourceFlag.NKJP1M | SourceFlag.KORBA

# Stage 00b: the source tables are exported as TSV files
# with this suffix.
TSV_SUFFIX = ".tsv"

# A table of these sources has a table for each value of the column.
PARTITIONS = SourceRegistry("PARTITIONS", {"korba": "layer"})

# Stage 00b token rows: key of the token summary within a record,
# column with the position of the record, and column with the
# number of the token in the record. The names are column names,
# not secrets (S105 false positives on "TOKEN").
TOKEN_ROWS_SUMMARY_KEY = "token_rows"  # noqa: S105
TOKEN_RECORD_COLUMN = "sentence"  # noqa: S105
TOKEN_INDEX_COLUMN = "token_index"  # noqa: S105

# The words that put a record in the public samples, by source, in
# sample_words.py. The names are prefixed to keep them apart from the
# similarly named constants of other stages (e.g. ccpl_table).

# The columns that name the words of a record, by source.
SAMPLE_FIELDS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "SAMPLE_FIELDS",
    {
        "it_english_borrowings": ("english", "polonized", "polish_equivalent"),
        "kaikki_enwiktionary": ("word",),
        "kaikki_plwiktionary": ("word",),
        "klauze_dog_names": ("derivative", "gloss"),
        "morphynet": ("source_word", "target_word"),
        "obserwatorium_uw": ("headword",),
        "ojikm_slownik": ("headword",),
        "plwordnet": ("written_form",),
        "polimorf": ("form",),
        "polish_wfn": ("word",),
        "sgjp": ("form",),
        "slangu_pl": ("headword",),
        "unisegments_metamorphosis": ("form",),
        "wiktionary_prefixes": ("prefix", "variants", "examples"),
        "wiktionary_suffixes": ("suffix", "variants", "examples"),
        "zabawa_english_loans": ("loan", "english_model"),
    },
)
# The columns with several words, which are separated by ``/,;``.
SAMPLE_LISTED_FIELDS = frozenset(
    {
        "english",
        "english_model",
        "examples",
        "loan",
        "polish_equivalent",
        "polonized",
        "variants",
    }
)
# Sources whose rows of Stage 00b are tokens, and the column of a token.
SAMPLE_TOKEN_COLUMNS = SourceRegistry(
    "SAMPLE_TOKEN_COLUMNS", {"ccpl": "orth", "nkjp1m": "tokens"}
)
# The separator of the words listed in one cell.
SAMPLE_SEPARATORS = re.compile(r"[/,;]")
