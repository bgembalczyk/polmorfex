"""Constants of the ``inflectional_segmentation`` stage."""

from polmorfex.core.constants import SAMPLE_MODULUS

DEFAULT_MIN_PREFIX_LEMMAS = 3


DEFAULT_MIN_STEM_LENGTH = 2


DEFAULT_MIN_ADVERB_STEM_LENGTH = 3


DEFAULT_SEGMENTATION_MODULUS = SAMPLE_MODULUS


DEFAULT_PROPAGATED_MODULUS = SAMPLE_MODULUS


DEFAULT_ADVERB_MODULUS = SAMPLE_MODULUS


DEFAULT_UNINFLECTED_MODULUS = SAMPLE_MODULUS


DEFAULT_ALTERNATION_MODULUS = SAMPLE_MODULUS


DEFAULT_NON_ALPHA_MODULUS = SAMPLE_MODULUS


MAX_PREFIX_LEN = 4


MAX_CLITIC_LEN = 5


MIN_INFINITIVE_LEN = 2


INFL_COLUMNS = [
    "word",
    "base_lemma",
    "prefix",
    "stem",
    "separator",
    "ending",
    "clitics",
    "morphs",
]


PROP_COLUMNS = ["word", "base_lemma", "base_morphs", "morphs"]


ADV_COLUMNS = [
    "word",
    "base_adj",
    "prefix",
    "stem",
    "suffix",
    "morphs",
    "propagated_morphs",
]


UNINFLECTED_COLUMNS = ["word", "pos"]


ALT_COLUMNS = ["word", "base_lemma", "stem", "reason"]


NON_ALPHA_COLUMNS = ["word", "base_lemma", "prefix", "stem", "ending"]


URL_COLUMNS = ["word", "base_lemma", "sources"]


MIN_TAG_PARTS = 3
