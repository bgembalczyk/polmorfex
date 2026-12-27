"""Constants of the pipeline stages."""

import re
from typing import TYPE_CHECKING

from polmorfex.core.source_registry import (
    SourceRegistry,
)

if TYPE_CHECKING:
    from polmorfex.pipeline.types import Hit

# Why a record goes aside when no condition holds for it: an empty
# reason and no columns.
NO_HIT: Hit = ("", ())

# Canonical stage names and their order; the single source of truth
# for every stage name used across the pipeline.
STAGES: tuple[str, ...] = (
    "00a",
    "00b",
    "00c",
    "00d",
)


# Stage 00b: the source tables are exported as TSV files
# with this suffix.
TSV_SUFFIX = ".tsv"
# Table summary key: the columns which the file leaves out, and the cell
# which each of them holds in every row.
DROPPED_COLUMNS_KEY = "dropped_columns"

# Stage 00b token rows: key of the token summary within a record,
# column with the position of the record, and column with the
# number of the token in the record. The names are column names,
# not secrets (S105 false positives on "TOKEN").
TOKEN_ROWS_SUMMARY_KEY = "token_rows"  # noqa: S105
TOKEN_RECORD_COLUMN = "sentence"  # noqa: S105
SENTENCE_START_COLUMN = "sentence_start"
TOKEN_INDEX_COLUMN = "token_index"  # noqa: S105

# The words that put a record in the public samples, by source, in
# sample_words.py. The names are prefixed to keep them apart from the
# similarly named constants of other stages (e.g. ccpl_table).

# The columns that name the words of a record, by source.
SAMPLE_FIELDS: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "SAMPLE_FIELDS",
    {},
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
SAMPLE_TOKEN_COLUMNS: SourceRegistry[str] = SourceRegistry(
    "SAMPLE_TOKEN_COLUMNS", {}
)
# The separator of the words listed in one cell.
SAMPLE_SEPARATORS = re.compile(r"[/,;]")

__all__ = [
    "NO_HIT",
    "SAMPLE_FIELDS",
    "SAMPLE_LISTED_FIELDS",
    "SAMPLE_SEPARATORS",
    "SAMPLE_TOKEN_COLUMNS",
    "SENTENCE_START_COLUMN",
    "STAGES",
    "TOKEN_INDEX_COLUMN",
    "TOKEN_RECORD_COLUMN",
    "TOKEN_ROWS_SUMMARY_KEY",
    "TSV_SUFFIX",
]
