"""Constants of the ``morph_stats`` stage."""

from polmorfex.pipeline.constants import (
    ANALYSIS_COMPOUND,
    ANALYSIS_INFLECTION,
    ANALYSIS_NO_CUT,
    ANALYSIS_PREFIX,
    ANALYSIS_PREFIX_SUFFIX,
    ANALYSIS_PROPAGATED_COMPOUND,
    ANALYSIS_PROPAGATED_PREFIX,
    ANALYSIS_PROPAGATED_PREFIX_SUFFIX,
    ANALYSIS_PROPAGATED_SUFFIX,
    ANALYSIS_PROPER_INFLECTION,
    ANALYSIS_SUFFIX,
)

DEFAULT_EXAMPLE_LIMIT = 5


INTERFIX_EXAMPLE_LIMIT = 10


MIN_MULTI_ROLES = 2


ROLE_ORDER = ("prefix", "stem", "interfix", "suffix", "ending", "clitic")


TOP_PATTERNS = 20


PREFIX_COLUMNS = [
    "morph",
    "kind",
    "total_words",
    "unique_lemmas",
    "deriv_lemmas",
    "infl_words",
    "propagated_words",
    "adverb_words",
    "compound_words",
    "unique_next_morphs",
    "deriv_source_pos",
    "deriv_target_pos",
    "word_pos_dist",
    "avg_word_len",
    "nkjp1m_words",
    "nkjp1m_freq_sum",
    "is_base_lemma",
    "other_roles",
    "examples",
]


SUFFIX_COLUMNS = [
    "morph",
    "kind",
    "canonical_forms",
    "total_words",
    "unique_lemmas",
    "deriv_lemmas",
    "propagated_words",
    "adverb_words",
    "compound_words",
    "unique_prev_morphs",
    "deriv_source_pos",
    "deriv_target_pos",
    "word_pos_dist",
    "avg_word_len",
    "nkjp1m_words",
    "nkjp1m_freq_sum",
    "is_base_lemma",
    "other_roles",
    "examples",
]


INTERFIX_COLUMNS = [
    "morph",
    "total_words",
    "unique_lemmas",
    "compound_lemmas",
    "propagated_words",
    "unique_left_stems",
    "unique_right_stems",
    "word_pos_dist",
    "avg_word_len",
    "nkjp1m_words",
    "nkjp1m_freq_sum",
    "is_base_lemma",
    "other_roles",
    "examples",
]


ENDING_COLUMNS = [
    "morph",
    "total_words",
    "citation_words",
    "inflected_words",
    "unique_lemmas",
    "unique_stems",
    "prefixed_words",
    "gram_classes",
    "word_pos_dist",
    "avg_word_len",
    "nkjp1m_words",
    "nkjp1m_freq_sum",
    "is_base_lemma",
    "other_roles",
    "examples",
]


CLITIC_COLUMNS = [
    "morph",
    "total_words",
    "unique_lemmas",
    "unique_stems",
    "unique_endings",
    "gram_classes",
    "word_pos_dist",
    "avg_word_len",
    "nkjp1m_words",
    "nkjp1m_freq_sum",
    "is_base_lemma",
    "other_roles",
    "examples",
]


SEPARATOR_COLUMNS = [
    "morph",
    "total_words",
    "unique_lemmas",
    "unique_stems",
    "unique_endings",
    "word_pos_dist",
    "avg_word_len",
    "nkjp1m_words",
    "nkjp1m_freq_sum",
    "examples",
]


STEM_COLUMNS = [
    "morph",
    "total_words",
    "unique_lemmas",
    "infl_words",
    "deriv_only_words",
    "compound_left_words",
    "compound_right_words",
    "adverb_words",
    "uninflected_words",
    "unique_prefixes",
    "unique_suffixes",
    "unique_endings",
    "word_pos_dist",
    "avg_word_len",
    "nkjp1m_words",
    "nkjp1m_freq_sum",
    "is_base_lemma",
    "other_roles",
    "examples",
]


MORPH_ROLES_COLUMNS = [
    "morph",
    "role_count",
    "roles",
    "total_words",
    "prefix_words",
    "stem_words",
    "interfix_words",
    "suffix_words",
    "ending_words",
    "clitic_words",
    "is_base_lemma",
]


INFL_SOURCES = frozenset(
    {
        ANALYSIS_INFLECTION,
        ANALYSIS_PROPER_INFLECTION,
        ANALYSIS_PROPAGATED_PREFIX,
        ANALYSIS_PROPAGATED_SUFFIX,
        ANALYSIS_PROPAGATED_PREFIX_SUFFIX,
        ANALYSIS_PROPAGATED_COMPOUND,
    }
)


DERIV_ONLY_SOURCES = frozenset(
    {
        ANALYSIS_COMPOUND,
        ANALYSIS_PREFIX,
        ANALYSIS_SUFFIX,
        ANALYSIS_PREFIX_SUFFIX,
        ANALYSIS_NO_CUT,
    }
)
