"""Constants of the ``relation_partition`` stage."""

from polmorfex.core.source_flags import SourceFlag
from polmorfex.readers import InflectionMeta

LEMMA_POS_FLAGS: tuple[tuple[InflectionMeta, str], ...] = (
    (InflectionMeta.LEMMA_POS_N, "N"),
    (InflectionMeta.LEMMA_POS_J, "J"),
    (InflectionMeta.LEMMA_POS_R, "R"),
    (InflectionMeta.LEMMA_POS_V, "V"),
)


NON_DICT_SOURCES = SourceFlag.NKJP1M | SourceFlag.KORBA
