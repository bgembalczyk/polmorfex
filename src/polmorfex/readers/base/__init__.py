"""Shared constants and JSON helpers for raw source reading."""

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
)
from polmorfex.readers.base.functions import (
    json_values,
)
from polmorfex.readers.base.inflection_meta import InflectionMeta

__all__ = [
    "ARCHAIC_QUALIFIERS",
    "COARSE_ADJ_POS",
    "COARSE_NOUN_POS",
    "COARSE_VERB_POS",
    "COMMON_NAME",
    "DIALECT_QUALIFIERS",
    "GER_TAG_MIN_PARTS",
    "NOMINAL_MODIFIER_POS",
    "PARTICIPLE_GERUND_POS",
    "PARTICIPLE_TAG_MIN_PARTS",
    "RARE_QUALIFIERS",
    "InflectionMeta",
    "json_values",
]
