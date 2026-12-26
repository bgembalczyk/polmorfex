"""Flags describing morphological metadata of word pairs."""

from enum import IntEnum

from polmorfex.readers.base.constants import (
    ARCHAIC_QUALIFIERS,
    COARSE_ADJ_POS,
    COARSE_NOUN_POS,
    COARSE_VERB_POS,
    DIALECT_QUALIFIERS,
    RARE_QUALIFIERS,
)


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

    @classmethod
    def from_lemma_pos(cls, pos: str) -> InflectionMeta:
        """Map a Morfeusz POS tag to a coarse ``LEMMA_POS_*`` flag."""
        if pos in COARSE_NOUN_POS:
            return cls.LEMMA_POS_N
        if pos in COARSE_ADJ_POS:
            return cls.LEMMA_POS_J
        if pos == "adv":
            return cls.LEMMA_POS_R
        if pos in COARSE_VERB_POS:
            return cls.LEMMA_POS_V
        return cls.NONE

    @classmethod
    def from_qualifiers(cls, raw_qual: str) -> InflectionMeta:
        """Map qualifiers to a single ``InflectionMeta`` flag."""
        if not raw_qual:
            return cls.HAS_UNQUALIFIED
        tokens_set = {
            tok.strip()
            for part in raw_qual.split("|")
            for tok in part.split(",")
            if tok.strip()
        }
        if tokens_set & ARCHAIC_QUALIFIERS:
            return cls.HAS_QUAL_ARCHAIC
        if tokens_set & DIALECT_QUALIFIERS:
            return cls.HAS_QUAL_DIALECT
        if tokens_set & RARE_QUALIFIERS:
            return cls.HAS_QUAL_RARE
        return cls.HAS_UNQUALIFIED
