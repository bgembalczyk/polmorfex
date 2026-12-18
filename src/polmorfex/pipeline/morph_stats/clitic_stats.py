"""The ``CliticStats`` class."""

from collections import Counter
from dataclasses import dataclass, field

from polmorfex.pipeline.morph_stats.base_morph_stats import BaseMorphStats


@dataclass(slots=True)
class CliticStats(BaseMorphStats):
    """Aggregated metadata for an agglutinative clitic morph."""

    stems: set[str] = field(default_factory=set)
    endings: set[str] = field(default_factory=set)
    gram_classes: Counter[str] = field(default_factory=Counter)
