"""The ``InterfixStats`` class."""

from dataclasses import dataclass, field

from polmorfex.pipeline.morph_stats.base_morph_stats import BaseMorphStats


@dataclass(slots=True)
class InterfixStats(BaseMorphStats):
    """Aggregated metadata for a single compound interfix morph."""

    compound_lemmas: set[str] = field(default_factory=set)
    propagated_words: int = 0
    left_stems: set[str] = field(default_factory=set)
    right_stems: set[str] = field(default_factory=set)
