"""Split and restore hyphen-delimited Kaikki identifier columns.

Re-exports the public API of the :mod:`polmorfex.pipeline.sense_id`
package.
"""

from polmorfex.pipeline.sense_id.constants import (
    EXTRA_SPLIT_IDS,
    SENSE_ID_COLUMN,
    SENSE_ID_COLUMNS,
    SENSE_ID_CONSTANTS,
    SENSE_ID_HASH_COLUMN,
    SENSE_ID_RE,
    SENSE_ID_SEPARATOR,
    SGJP_LEMMA_COLUMN,
    SGJP_LEMMA_OPTIONAL,
    SGJP_LEMMA_PARTS,
    SGJP_LEMMA_RE,
    SGJP_LEMMA_SEPARATOR,
    SPLIT_ID_COLUMNS_KEY,
    TWO_PARTS,
)
from polmorfex.pipeline.sense_id.derived_id_part import DerivedIdPart
from polmorfex.pipeline.sense_id.functions import (
    collapse_column_names,
    compile_split_id_restorer,
    expand_column_names,
    expand_row_values,
    key_read_columns,
    key_values_from_batch,
    restore_split_id_cells,
    split_id_columns_for,
    split_id_metadata,
)
from polmorfex.pipeline.sense_id.split_id_spec import SplitIdSpec

__all__ = [
    "EXTRA_SPLIT_IDS",
    "SENSE_ID_COLUMN",
    "SENSE_ID_COLUMNS",
    "SENSE_ID_CONSTANTS",
    "SENSE_ID_HASH_COLUMN",
    "SENSE_ID_RE",
    "SENSE_ID_SEPARATOR",
    "SGJP_LEMMA_COLUMN",
    "SGJP_LEMMA_OPTIONAL",
    "SGJP_LEMMA_PARTS",
    "SGJP_LEMMA_RE",
    "SGJP_LEMMA_SEPARATOR",
    "SPLIT_ID_COLUMNS_KEY",
    "TWO_PARTS",
    "DerivedIdPart",
    "SplitIdSpec",
    "collapse_column_names",
    "compile_split_id_restorer",
    "expand_column_names",
    "expand_row_values",
    "key_read_columns",
    "key_values_from_batch",
    "restore_split_id_cells",
    "split_id_columns_for",
    "split_id_metadata",
]
