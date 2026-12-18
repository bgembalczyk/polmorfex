"""Constants of the pipeline stages."""

from polmorfex.core.paths import (
    DERIV_SEGMENTATION_FILES,
)

ITEM_COLUMN = "lemma"

PREFIX_TABLE, SUFFIX_TABLE, PREFIX_SUFFIX_TABLE = DERIV_SEGMENTATION_FILES

COMPOUND_COLUMNS = ["word", "before", "chain", "after", "stems"]
