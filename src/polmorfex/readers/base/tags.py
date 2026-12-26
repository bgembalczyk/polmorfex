"""Helpers mapping POS tags to metadata flags."""

from polmorfex.readers.base.constants import (
    GER_TAG_MIN_PARTS,
    NOMINAL_MODIFIER_POS,
    PARTICIPLE_GERUND_POS,
    PARTICIPLE_TAG_MIN_PARTS,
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
