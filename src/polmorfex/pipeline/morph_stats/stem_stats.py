"""The ``StemStats`` class."""

from dataclasses import dataclass, field

from polmorfex.pipeline.morph_stats.base_morph_stats import BaseMorphStats


@dataclass(slots=True)
class StemStats(BaseMorphStats):
    """Aggregated metadata for a single stem morph."""

    infl_words: int = 0
    deriv_only_words: int = 0
    compound_left_words: int = 0
    compound_right_words: int = 0
    adverb_words: int = 0
    uninflected_words: int = 0
    prefixes: set[str] = field(default_factory=set)
    suffixes: set[str] = field(default_factory=set)
    endings: set[str] = field(default_factory=set)
