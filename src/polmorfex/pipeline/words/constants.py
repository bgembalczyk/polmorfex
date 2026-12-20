"""Sizes, separators and column names of the word list."""

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.source_flags import Capability, sources_with

# The shared sample modulus: some hundreds of several million words.
DEFAULT_WORD_LIST_MODULUS = SAMPLE_MODULUS
BUCKETS = 64
PART_SEPARATOR = "\x1e"
# Words a worker holds before writing them out; bounds its memory, or
# the workers together swap.
FLUSH_WORDS = 200_000
# A word one of these lists is spared by some filters.
DICTIONARIES = sources_with(Capability.DICTIONARY)
# Set-valued columns, in table order.
SET_COLUMNS = (
    "sources",
    "lemma_in",
    "lemmas",
    "pos",
    "name_types",
    "qualifiers",
    "segmentations",
    "affixes",
    "formations",
    "origin",
    "homonyms",
    "source_pos",
    "casing",
)
WORD_COLUMNS = ("word", *SET_COLUMNS, "freq")
SOURCE_COLUMNS = ("sources", "lemma_in")
