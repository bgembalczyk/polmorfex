"""Entries and the parsing helpers shared by the sources."""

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
from polmorfex.readers.base.entry import Entry
from polmorfex.readers.base.functions import (
    joined,
    json_values,
    single_word,
)
from polmorfex.readers.base.inflection_meta import InflectionMeta
from polmorfex.readers.base.tags import (
    is_base_participle_gerund_tag,
    tag_pos_meta,
)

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
    "Entry",
    "InflectionMeta",
    "is_base_participle_gerund_tag",
    "joined",
    "json_values",
    "single_word",
    "tag_pos_meta",
]
