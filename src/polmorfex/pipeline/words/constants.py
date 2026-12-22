"""Sizes, separators and column names of the word list."""

from polmorfex.core.source_flags import (
    LEMMA_SOURCES,
    Capability,
    sources_with,
)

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
# Positions of the lemma-in and homonyms columns in WORD_COLUMNS.
LEMMA_IN_COL = WORD_COLUMNS.index("lemma_in")
HOMONYMS_COL = WORD_COLUMNS.index("homonyms")
# Bit mask of the lemma sources the lemma index accepts.
ACCEPTED_LEMMA_MASK = sum(LEMMA_SOURCES)
# Optional batch columns gathered with the words: (table, source) pairs.
BATCH_EXTRA_COLUMNS = (
    ("pos", "pos"),
    ("name_types", "name_type"),
    ("qualifiers", "qualifiers"),
    ("segmentations", "segmentation"),
    ("affixes", "affix"),
    ("formations", "formation"),
    ("origin", "origin"),
)
