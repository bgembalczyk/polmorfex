"""The ``SuffixStats`` class."""

from dataclasses import dataclass, field

from polmorfex.pipeline.morph_stats.base_morph_stats import BaseMorphStats


@dataclass(slots=True)
class SuffixStats(BaseMorphStats):
    """Aggregated metadata for a single surface suffix morph."""

    kinds: set[str] = field(default_factory=set)
    canonical_forms: set[str] = field(default_factory=set)
    deriv_lemmas: set[str] = field(default_factory=set)
    propagated_words: int = 0
    adverb_words: int = 0
    compound_words: int = 0
    prev_morphs: set[str] = field(default_factory=set)
