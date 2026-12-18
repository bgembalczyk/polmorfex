"""The ``SeparatorStats`` class."""

from dataclasses import dataclass, field

from polmorfex.pipeline.morph_stats.base_morph_stats import BaseMorphStats


@dataclass(slots=True)
class SeparatorStats(BaseMorphStats):
    """Aggregated metadata for an orthographic separator morph."""

    stems: set[str] = field(default_factory=set)
    endings: set[str] = field(default_factory=set)
