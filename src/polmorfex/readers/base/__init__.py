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
    TAB_QUALIFIER_COL,
    TAB_SEMANTIC_COL,
    TAB_TAG_COL,
)
from polmorfex.readers.base.entry import Entry
from polmorfex.readers.base.functions import (
    joined,
    json_values,
    single_word,
    variants,
)
from polmorfex.readers.base.inflection_meta import InflectionMeta
from polmorfex.readers.base.tags import (
    common_lemma_pos_flag,
    is_base_participle_gerund_tag,
    qualifier_meta,
    tab_meta,
    tag_pos_meta,
)
from polmorfex.readers.base.types import EntryReader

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
    "TAB_QUALIFIER_COL",
    "TAB_SEMANTIC_COL",
    "TAB_TAG_COL",
    "Entry",
    "EntryReader",
    "InflectionMeta",
    "common_lemma_pos_flag",
    "is_base_participle_gerund_tag",
    "joined",
    "json_values",
    "qualifier_meta",
    "single_word",
    "tab_meta",
    "tag_pos_meta",
    "variants",
]
