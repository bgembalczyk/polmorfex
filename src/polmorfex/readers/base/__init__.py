"""Base class and shared parsing helpers for per-source readers."""

from polmorfex.readers.base.constants import (
    ARCHAIC_QUALIFIERS,
    COARSE_ADJ_POS,
    COARSE_NOUN_POS,
    COARSE_VERB_POS,
    COMMON_NAME,
    DIALECT_QUALIFIERS,
    GER_TAG_MIN_PARTS,
    MIN_PARALLEL_BYTES,
    NOMINAL_MODIFIER_POS,
    PARTICIPLE_GERUND_POS,
    PARTICIPLE_TAG_MIN_PARTS,
    RARE_QUALIFIERS,
)
from polmorfex.readers.base.entry import Entry
from polmorfex.readers.base.files import (
    declared_files,
    lines,
    split_byte_ranges,
)
from polmorfex.readers.base.functions import (
    cells,
    joined,
    json_values,
    plain_as_rich,
    single_word,
    text_lines,
    variants,
)
from polmorfex.readers.base.inflection_meta import InflectionMeta
from polmorfex.readers.base.reader import Reader
from polmorfex.readers.base.tags import (
    common_lemma_pos_flag,
    is_base_participle_gerund_tag,
    qualifier_meta,
    tag_pos_meta,
)
from polmorfex.readers.base.types import (
    EntryReader,
    Parser,
    Record,
    RichParser,
    RichRecord,
)

__all__ = [
    "ARCHAIC_QUALIFIERS",
    "COARSE_ADJ_POS",
    "COARSE_NOUN_POS",
    "COARSE_VERB_POS",
    "COMMON_NAME",
    "DIALECT_QUALIFIERS",
    "GER_TAG_MIN_PARTS",
    "MIN_PARALLEL_BYTES",
    "NOMINAL_MODIFIER_POS",
    "PARTICIPLE_GERUND_POS",
    "PARTICIPLE_TAG_MIN_PARTS",
    "RARE_QUALIFIERS",
    "Entry",
    "EntryReader",
    "InflectionMeta",
    "Parser",
    "Reader",
    "Record",
    "RichParser",
    "RichRecord",
    "cells",
    "common_lemma_pos_flag",
    "declared_files",
    "is_base_participle_gerund_tag",
    "joined",
    "json_values",
    "lines",
    "plain_as_rich",
    "qualifier_meta",
    "single_word",
    "split_byte_ranges",
    "tag_pos_meta",
    "text_lines",
    "variants",
]
