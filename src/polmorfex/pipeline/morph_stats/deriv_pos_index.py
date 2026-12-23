"""The ``DerivPosIndex`` class."""

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.pipeline.morph_stats.counters import format_counter

if TYPE_CHECKING:
    from collections.abc import Iterable


@dataclass(frozen=True, slots=True)
class DerivPosIndex:
    """Derivational ``source_pos``/``target_pos`` by lemma."""

    source_pos: dict[str, set[str]]
    target_pos: dict[str, set[str]]

    def counts_for(self, lemmas: Iterable[str]) -> tuple[str, str]:
        """Format POS tag counters aggregated over the given lemmas."""
        src: Counter[str] = Counter()
        tgt: Counter[str] = Counter()
        for lemma in lemmas:
            for tag in self.source_pos.get(lemma, ()):
                src[tag] += 1
            for tag in self.target_pos.get(lemma, ()):
                tgt[tag] += 1
        return format_counter(src), format_counter(tgt)
