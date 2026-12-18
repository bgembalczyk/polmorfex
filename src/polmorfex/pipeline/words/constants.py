"""Sizes, separators and column names of the word list."""

import re

# Two thousand or so of several million words, under the 512 kB limit.
DEFAULT_WORD_LIST_MODULUS = 3000
BUCKETS = 64
PART_SEPARATOR = "\x1e"
# Soft hyphens and zero-width characters make look-alike duplicates.
INVISIBLE = re.compile("[\u00ad\u200b-\u200f\ufe0f]")
GLUED = '?!…:;,)]}/("'
# Words a worker holds before writing them out; bounds its memory, or
# the workers together swap.
FLUSH_WORDS = 200_000
# A word one of these lists is spared by some filters.
DICTIONARIES = frozenset(
    {
        "sgjp",
        "polimorf",
        "polish_wfn",
        "morphynet",
        "unisegments_metamorphosis",
        "kaikki_plwiktionary",
        "kaikki_enwiktionary",
        "plwordnet",
    }
)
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
    "casing",
)
WORD_COLUMNS = ("word", *SET_COLUMNS, "freq")
SOURCE_COLUMNS = ("sources", "lemma_in")
