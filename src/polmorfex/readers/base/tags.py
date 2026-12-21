"""Helpers mapping POS tags and qualifiers to metadata flags."""

from polmorfex.readers.base.constants import (
    ARCHAIC_QUALIFIERS,
    COARSE_ADJ_POS,
    COARSE_NOUN_POS,
    COARSE_VERB_POS,
    COMMON_NAME,
    DIALECT_QUALIFIERS,
    GER_TAG_MIN_PARTS,
    NOMINAL_MODIFIER_POS,
    PARTICIPLE_GERUND_POS,
    PARTICIPLE_TAG_MIN_PARTS,
    RARE_QUALIFIERS,
    TAB_QUALIFIER_COL,
    TAB_SEMANTIC_COL,
    TAB_TAG_COL,
)
from polmorfex.readers.base.inflection_meta import InflectionMeta


def is_base_participle_gerund_tag(parts: list[str]) -> bool:
    """Return True if ``parts`` is a citation gerund or participle."""
    pos = parts[0]
    if pos == "ger":
        return (
            len(parts) >= GER_TAG_MIN_PARTS
            and parts[1] == "sg"
            and "nom" in parts[2].split(".")
        )
    if pos in {"pact", "ppas"}:
        return (
            len(parts) >= PARTICIPLE_TAG_MIN_PARTS
            and parts[1] == "sg"
            and "nom" in parts[2].split(".")
            and "m1" in parts[3].split(".")
        )
    return False


def tag_pos_meta(tag: str) -> int:
    """Extract POS-derived ``InflectionMeta`` flags from ``tag``."""
    parts = tag.split(":")
    pos = parts[0]
    meta: int = (
        InflectionMeta.HAS_BREV
        if pos == "brev"
        else InflectionMeta.HAS_NON_BREV
    )
    if pos in PARTICIPLE_GERUND_POS:
        meta |= InflectionMeta.HAS_PARTICIPLE_GERUND
        if is_base_participle_gerund_tag(parts):
            meta |= InflectionMeta.HAS_BASE_PARTICIPLE_GERUND
    elif pos:
        meta |= InflectionMeta.HAS_NON_PARTICIPLE_GERUND
        if pos in NOMINAL_MODIFIER_POS:
            meta |= InflectionMeta.HAS_NOMINAL_MODIFIER
    return meta


def common_lemma_pos_flag(pos: str) -> InflectionMeta:
    """Map a Morfeusz POS tag to a coarse ``LEMMA_POS_*`` flag."""
    if pos in COARSE_NOUN_POS:
        return InflectionMeta.LEMMA_POS_N
    if pos in COARSE_ADJ_POS:
        return InflectionMeta.LEMMA_POS_J
    if pos == "adv":
        return InflectionMeta.LEMMA_POS_R
    if pos in COARSE_VERB_POS:
        return InflectionMeta.LEMMA_POS_V
    return InflectionMeta.NONE


def coarse_pos(tag: str) -> str:
    """Return ``N``, ``J``, ``R`` or ``V`` for a tag, else nothing."""
    flag = common_lemma_pos_flag(tag.split(":", 1)[0])
    return flag.name.removeprefix("LEMMA_POS_") if flag.name else ""


def qualifier_meta(raw_qual: str) -> InflectionMeta:
    """Map dictionary qualifiers to a single ``InflectionMeta`` flag."""
    if not raw_qual:
        return InflectionMeta.HAS_UNQUALIFIED
    tokens_set = {
        tok.strip()
        for part in raw_qual.split("|")
        for tok in part.split(",")
        if tok.strip()
    }
    if tokens_set & ARCHAIC_QUALIFIERS:
        return InflectionMeta.HAS_QUAL_ARCHAIC
    if tokens_set & DIALECT_QUALIFIERS:
        return InflectionMeta.HAS_QUAL_DIALECT
    if tokens_set & RARE_QUALIFIERS:
        return InflectionMeta.HAS_QUAL_RARE
    return InflectionMeta.HAS_UNQUALIFIED


def tab_meta(parts: list[str]) -> int:
    """Compute ``InflectionMeta`` flags for a Morfeusz tab row."""
    tag = parts[TAB_TAG_COL] if len(parts) > TAB_TAG_COL else ""
    meta = tag_pos_meta(tag)
    sem = (
        parts[TAB_SEMANTIC_COL].strip()
        if len(parts) > TAB_SEMANTIC_COL
        else ""
    )
    if not sem or COMMON_NAME in sem.split("|"):
        meta |= InflectionMeta.HAS_COMMON
        meta |= common_lemma_pos_flag(tag.split(":", 1)[0])
    else:
        meta |= InflectionMeta.HAS_PROPER
    qual = (
        parts[TAB_QUALIFIER_COL].strip()
        if len(parts) > TAB_QUALIFIER_COL
        else ""
    )
    meta |= qualifier_meta(qual)
    return int(meta)
