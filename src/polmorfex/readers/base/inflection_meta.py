"""Flags describing morphological metadata of word pairs."""

from enum import IntEnum


class InflectionMeta(IntEnum):
    """Per-pair source metadata flags collected in Stage 02."""

    NONE = 0
    HAS_BREV = 1 << 0
    HAS_NON_BREV = 1 << 1
    HAS_PROPER = 1 << 2
    HAS_COMMON = 1 << 3
    HAS_PARTICIPLE_GERUND = 1 << 4
    HAS_NON_PARTICIPLE_GERUND = 1 << 5
    HAS_NOMINAL_MODIFIER = 1 << 6
    HAS_BASE_PARTICIPLE_GERUND = 1 << 7
    LEMMA_POS_N = 1 << 8
    LEMMA_POS_J = 1 << 9
    LEMMA_POS_R = 1 << 10
    LEMMA_POS_V = 1 << 11
    HAS_QUAL_ARCHAIC = 1 << 12
    HAS_QUAL_DIALECT = 1 << 13
    HAS_QUAL_RARE = 1 << 14
    HAS_UNQUALIFIED = 1 << 15
