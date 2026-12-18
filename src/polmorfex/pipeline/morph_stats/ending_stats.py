"""The ``EndingStats`` class."""

from collections import Counter
from dataclasses import dataclass, field

from polmorfex.pipeline.morph_stats.base_morph_stats import BaseMorphStats


@dataclass(slots=True)
class EndingStats(BaseMorphStats):
    """Aggregated metadata for a single inflectional ending morph."""

    citation_words: int = 0
    inflected_words: int = 0
    stems: set[str] = field(default_factory=set)
    prefixed_words: int = 0
    gram_classes: Counter[str] = field(default_factory=Counter)
