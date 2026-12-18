"""The ``_SortContext`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections import Counter

    from polmorfex.core.io import (
        SampledTsvWriter,
    )
    from polmorfex.pipeline.derivational_segmentation.sorted_outputs import (
        SortedOutputs,
    )


@dataclass(slots=True)
class SortContext:
    """Tables and counters the word sorting writes to."""

    tables: dict[str, SampledTsvWriter]
    morph_counts: dict[str, Counter[str]]
    morph_sources: dict[str, dict[str, int]]
    sample_modulus: int
    out: SortedOutputs

    def record_morph(self, name: str, morph: str, sources: int) -> None:
        """Count ``morph`` and merge its ``sources``."""
        self.morph_counts[name][morph] += 1
        masks = self.morph_sources[name]
        masks[morph] = masks.get(morph, 0) | sources
