"""Constants of the ``derivational_segmentation`` stage."""

from polmorfex.core.paths import (
    PREFIX_SEGMENTATIONS_FILENAME,
    PREFIX_SUFFIX_SEGMENTATIONS_FILENAME,
    SUFFIX_SEGMENTATIONS_FILENAME,
)

COLUMNS = ["word", "morphs", "sources"]


TABLE_FILENAMES = {
    "prefix": PREFIX_SEGMENTATIONS_FILENAME,
    "suffix": SUFFIX_SEGMENTATIONS_FILENAME,
    "prefix_suffix": PREFIX_SUFFIX_SEGMENTATIONS_FILENAME,
}


MORPH_LISTS = ("prefixes", "suffixes", "stems")


AMBIGUOUS_CUT_COLUMNS = ["word", "morphs", "reason", "sources"]


DEFERRED_COLUMNS = [
    "word",
    "base_lemma",
    "relation",
    "morpheme",
    "affix_type",
    "reason",
]
