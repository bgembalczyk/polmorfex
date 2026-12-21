"""Constants of the pipeline stages."""

from polmorfex.core.paths import (
    DERIV_SEGMENTATION_FILES,
)
from polmorfex.core.source_flags import SourceFlag
from polmorfex.readers import InflectionMeta

ITEM_COLUMN = "lemma"

PREFIX_TABLE, SUFFIX_TABLE, PREFIX_SUFFIX_TABLE = DERIV_SEGMENTATION_FILES

COMPOUND_COLUMNS = ["word", "before", "chain", "after", "stems"]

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
