"""The ``PrefixStats`` class."""

from dataclasses import dataclass, field

from polmorfex.pipeline.morph_stats.base_morph_stats import BaseMorphStats


@dataclass(slots=True)
class PrefixStats(BaseMorphStats):
    """Aggregated metadata for a single prefix morph."""

    kinds: set[str] = field(default_factory=set)
    deriv_lemmas: set[str] = field(default_factory=set)
    infl_words: int = 0
    propagated_words: int = 0
    adverb_words: int = 0
    compound_words: int = 0
    next_morphs: set[str] = field(default_factory=set)
