"""Constants of the ``morph_inventory`` stage."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.pipeline.types import IdentityMeta, InflMeta

DEFAULT_WORD_SAMPLE_MODULUS = 1500


DEFAULT_STEM_SAMPLE_MODULUS = 100


# Number of examples ``StreamAudit`` keeps for each kind.
EXAMPLE_LIMIT = 3


WORD_MORPHS_COLUMNS = [
    "word",
    "base_lemma",
    "morphs",
    "morph_types",
    "morph_count",
    "analysis_source",
    "is_citation_form",
    "pos",
    "sources",
    "nkjp1m_freq",
    "tags",
]


EMPTY_ID: IdentityMeta = (0, "", 0, "")


EMPTY_INFL: InflMeta = (0, 0, "")
