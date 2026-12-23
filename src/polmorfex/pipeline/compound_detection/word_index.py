"""The ``WordIndex`` class."""

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.pipeline.compound_detection.boundaries import Boundaries
from polmorfex.pipeline.compound_detection.boundary_acc import BoundaryAcc

if TYPE_CHECKING:
    from polmorfex.pipeline.types import MorphSplits, ParentRel


@dataclass(frozen=True, slots=True)
class WordIndex:
    """Known splits and parent relations of the words, for lookup."""

    pref_splits: MorphSplits
    suf_splits: MorphSplits
    known: frozenset[str]
    parents_02: dict[str, tuple[ParentRel, ...]]

    def boundaries_for(self, word: str) -> Boundaries:
        """Gather valid boundaries of ``word`` from Stage 03b and 02."""
        acc = BoundaryAcc(
            pref_ends={0},
            suf_starts={len(word)},
            pref_cuts=set(),
            suf_at=defaultdict(set),
        )

        direct_cuts: list[tuple[str, int]] = []
        if word in self.pref_splits:
            direct_cuts.append(("prefix", len(self.pref_splits[word][0])))
        if word in self.suf_splits:
            direct_cuts.append(("suffix", len(self.suf_splits[word][0])))

        initial = (word, 0, len(word))
        visited: set[tuple[str, int, int]] = {initial}
        queue: list[tuple[str, int, int]] = [initial]
        while queue:
            state = queue.pop()
            for nxt in acc.expand(state, self):
                if nxt not in visited:
                    visited.add(nxt)
                    queue.append(nxt)

        return Boundaries(
            pref_ends=frozenset(acc.pref_ends),
            suf_starts=frozenset(acc.suf_starts),
            pref_cuts=frozenset(acc.pref_cuts),
            suf_at={
                pos: frozenset(morphs) for pos, morphs in acc.suf_at.items()
            },
            direct_cuts=tuple(direct_cuts),
        )
