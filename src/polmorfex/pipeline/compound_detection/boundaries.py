"""The ``Boundaries`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.pipeline.types import MorphSplits


@dataclass(frozen=True, slots=True)
class Boundaries:
    """Frozen boundary positions collected for one word."""

    pref_ends: frozenset[int]
    suf_starts: frozenset[int]
    pref_cuts: frozenset[int]
    suf_at: dict[int, frozenset[str]]
    direct_cuts: tuple[tuple[str, int], ...]

    def valid_chain_end(
        self,
        start: int,
        end: int,
        parts: tuple[str, ...],
        suf_splits: MorphSplits,
    ) -> bool:
        """Check 03b/02 boundary and cut alignment for a candidate."""
        if end not in self.suf_starts:
            return False

        pos = start
        chain_bounds = {start, end}
        for part in parts:
            pos += len(part)
            chain_bounds.add(pos)

        last_stem = parts[-1]
        last_start = end - len(last_stem)
        for direct_kind, direct_cut in self.direct_cuts:
            if not (start < direct_cut < end) or direct_cut in chain_bounds:
                continue
            if direct_kind != "suffix" or not (last_start < direct_cut < end):
                return False
            split = suf_splits.get(last_stem)
            if split is None or len(split[0]) != direct_cut - last_start:
                return False
        return True

    def interfix_allowed(
        self,
        word: str,
        interfix: str,
        start: int,
        end: int,
    ) -> bool:
        """Return True if ``interfix`` fits at ``end`` of a part."""
        if not word.startswith(interfix, end):
            return False
        if end in self.pref_cuts and end > start:
            return False
        return not (
            interfix
            and any(
                morph.startswith(interfix)
                for morph in self.suf_at.get(end, ())
            )
        )
