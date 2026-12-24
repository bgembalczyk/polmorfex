"""The ``ChainConfig`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from polmorfex.core.morphology import INTERFIXES, O_INTERFIX
from polmorfex.pipeline.compound_detection.chains import pick_longer

if TYPE_CHECKING:
    from polmorfex.pipeline.compound_detection.boundaries import Boundaries
    from polmorfex.pipeline.compound_detection.types import Chain
    from polmorfex.pipeline.types import MorphSplits


@dataclass(frozen=True, slots=True)
class ChainConfig:
    """Stems and limits used to find a compound chain."""

    first_stems: frozenset[str]
    last_stems: frozenset[str]
    continue_stems: frozenset[str]
    interfixes: tuple[str, ...]
    min_stem_length: int

    def find_chain(
        self,
        word: str,
        boundaries: Boundaries,
        suf_splits: MorphSplits,
    ) -> Chain | None:
        """Return the longest morphologically aligned interfix chain."""
        if not self.interfixes or not any(
            interfix in word for interfix in self.interfixes
        ):
            return None
        best: Chain | None = None

        def walk(start: int, at: int, parts: tuple[str, ...]) -> None:
            """Explore candidate chains from the current position."""
            nonlocal best
            for end in range(at + self.min_stem_length, len(word) + 1):
                seg = word[at:end]
                if (
                    parts
                    and seg in self.last_stems
                    and boundaries.valid_chain_end(
                        start, end, (*parts, seg), suf_splits
                    )
                ):
                    best = pick_longer(best, (start, end, (*parts, seg)))
                allowed = (
                    self.first_stems if not parts else self.continue_stems
                )
                if seg not in allowed:
                    continue
                for interfix in self.interfixes:
                    if boundaries.interfix_allowed(word, interfix, start, end):
                        walk(
                            start, end + len(interfix), (*parts, seg, interfix)
                        )

        for prefix_end in sorted(boundaries.pref_ends):
            if prefix_end < len(word):
                walk(prefix_end, prefix_end, ())
        return best

    @classmethod
    def for_o(
        cls,
        word_stems: frozenset[str],
        o_stems: frozenset[str],
        min_stem_length: int,
    ) -> ChainConfig:
        """Config for chains through the -o- interfix."""
        return cls(
            first_stems=o_stems,
            last_stems=word_stems,
            continue_stems=o_stems | word_stems,
            interfixes=(O_INTERFIX,),
            min_stem_length=min_stem_length,
        )

    @classmethod
    def for_other_interfixes(
        cls,
        word_stems: frozenset[str],
        min_stem_length: int,
        zero_interfix: Literal[True, False],
    ) -> ChainConfig:
        """Config for chains through interfixes other than -o-."""
        other_interfixes = tuple(
            "" if interfix == "0" else interfix
            for interfix in INTERFIXES
            if interfix != O_INTERFIX and (interfix != "0" or zero_interfix)
        )
        return cls(
            first_stems=word_stems,
            last_stems=word_stems,
            continue_stems=word_stems,
            interfixes=other_interfixes,
            min_stem_length=min_stem_length,
        )
