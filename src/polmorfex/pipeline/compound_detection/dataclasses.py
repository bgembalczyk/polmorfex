"""Dataclasses of the ``compound_detection`` stage."""

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.morphology import SplitReason, split_prefix, split_suffix
from polmorfex.core.paths import (
    DEFAULT_COMPOUNDS_DIR,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
)

if TYPE_CHECKING:
    from pathlib import Path

# Local type aliases to avoid circular imports
if TYPE_CHECKING:
    ParentRel = tuple[str, str, str]  # base_lemma, morpheme, affix_type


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
        suf_splits: dict[str, tuple[str, str]],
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


@dataclass(frozen=True, slots=True)
class ChainConfig:
    """Stems and limits used to find a compound chain."""

    first_stems: frozenset[str]
    last_stems: frozenset[str]
    continue_stems: frozenset[str]
    interfixes: tuple[str, ...]
    min_stem_length: int


@dataclass(frozen=True, slots=True)
class CompoundDetectionOptions:
    """Paths and parameters for compound detection."""

    derivations_seg_dir: Path = DEFAULT_DERIVATIONAL_SEG_DIR
    word_relations_dir: Path | None = DEFAULT_WORD_RELATIONS_DIR
    output_dir: Path = DEFAULT_COMPOUNDS_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    sample_modulus: int = SAMPLE_MODULUS
    min_stem_length: int = 3
    zero_interfix: bool = False


@dataclass(frozen=True, slots=True)
class CompoundDetectionResult:
    """Summary of a completed compound detection."""

    words_path: Path
    compounds_o_path: Path
    compounds_other_path: Path
    summary_path: Path
    words: dict[str, int]
    compounds: dict[str, int]
    elapsed_seconds: float


@dataclass(frozen=True, slots=True)
class WordIndex:
    """Known splits and parent relations of the words, for lookup."""

    pref_splits: dict[str, tuple[str, str]]
    suf_splits: dict[str, tuple[str, str]]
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


@dataclass(frozen=True, slots=True)
class CompoundPaths:
    """Output paths prepared for the compound detection tables."""

    out: Path
    words_path: Path
    summary_path: Path
    compounds_o_path: Path
    compounds_other_path: Path


@dataclass(frozen=True, slots=True)
class MorphologyData:
    """Morphology data loaded once for compound detection."""

    pref_splits: dict[str, tuple[str, str]]
    suf_splits: dict[str, tuple[str, str]]
    per_table: dict[str, int]
    words: set[str]
    known: frozenset[str]
    index: WordIndex
    o_stems: frozenset[str]
    word_stems: frozenset[str]
    masks: dict[str, int]


@dataclass(frozen=True, slots=True)
class CompoundRows:
    """Compound rows found for the two interfix configurations."""

    compounds_o: list[str]
    compounds_other: list[str]
