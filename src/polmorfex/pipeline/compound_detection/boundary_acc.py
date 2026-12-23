"""The ``BoundaryAcc`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.morphology import SplitReason, split_prefix, split_suffix

if TYPE_CHECKING:
    from collections import defaultdict

    from polmorfex.pipeline.compound_detection.word_index import WordIndex


@dataclass(slots=True)
class BoundaryAcc:
    """Mutable accumulator of the boundaries of one word."""

    pref_ends: set[int]
    suf_starts: set[int]
    pref_cuts: set[int]
    suf_at: defaultdict[int, set[str]]

    def expand(
        self, state: tuple[str, int, int], index: WordIndex
    ) -> list[tuple[str, int, int]]:
        """Follow the known splits one step from ``state``."""
        cur, off, end = state
        next_states: list[tuple[str, int, int]] = []
        if cur in index.pref_splits:
            head, tail = index.pref_splits[cur]
            new_off = off + len(head)
            self.pref_ends.add(new_off)
            self.pref_cuts.add(new_off)
            next_states.append((tail, new_off, end))
        if cur in index.suf_splits:
            head, tail = index.suf_splits[cur]
            cut_pos = off + len(head)
            self.suf_starts.add(cut_pos)
            self.suf_at[cut_pos].add(tail)
            if head in index.known:
                next_states.append((head, off, cut_pos))
        for base, morph, atype in index.parents_02.get(cur, ()):
            if atype == "prefix":
                split = split_prefix(cur, base, morph)
                if not isinstance(split, SplitReason):
                    new_off = off + split[0]
                    self.pref_ends.add(new_off)
                    self.pref_cuts.add(new_off)
                    next_states.append((base, new_off, end))
            elif atype == "suffix":
                split = split_suffix(cur, base, morph)
                if not isinstance(split, SplitReason):
                    cut_pos = off + split[0]
                    self.suf_starts.add(cut_pos)
                    self.suf_at[cut_pos].add(morph)
                    next_states.append((base, off, off + len(base)))
        return next_states
