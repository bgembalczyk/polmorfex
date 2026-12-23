"""The ``DerivationalSplits`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.pipeline.morph_stats.typed_span import TypedSpan

if TYPE_CHECKING:
    from collections.abc import Mapping

    from polmorfex.pipeline.types import CompoundSplit


@dataclass(frozen=True, slots=True)
class DerivationalSplits:
    """Active derivational segmentation maps for span construction."""

    prefix: dict[str, str]
    suffix: dict[str, str]
    prefix_suffix: dict[str, str]

    def suffix_cut_for_word(self, word: str) -> tuple[int, str] | None:
        """Return the suffix cut of ``word`` and its suffix, if any."""
        suff_morphs = self.suffix.get(word)
        if suff_morphs is not None:
            stem_part, suffix_part = suff_morphs.split(MORPH_SEPARATOR, 1)
            return len(stem_part), suffix_part
        ps_morphs = self.prefix_suffix.get(word)
        if ps_morphs is not None:
            pref_part, stem_part, suffix_part = ps_morphs.split(
                MORPH_SEPARATOR
            )
            return len(pref_part) + len(stem_part), suffix_part
        return None

    @staticmethod
    def _compound_spans(
        compound: CompoundSplit,
        suffix_cut: tuple[int, str] | None,
    ) -> tuple[TypedSpan, ...]:
        """Build the typed spans of a compound split."""
        before, chain, after = compound
        spans: list[TypedSpan] = []
        pos = 0
        if before:
            spans.append(TypedSpan(pos, pos + len(before), "prefix", before))
            pos += len(before)
        for idx, part in enumerate(chain.split(MORPH_SEPARATOR)):
            role = "stem" if idx % 2 == 0 else "interfix"
            spans.append(TypedSpan(pos, pos + len(part), role))
            pos += len(part)
        if after:
            spans.append(TypedSpan(pos, pos + len(after), "suffix", after))
        if suffix_cut is not None:
            cut, suffix_part = suffix_cut
            refined: list[TypedSpan] = []
            for span in spans:
                if span.start < cut < span.end:
                    refined.append(
                        TypedSpan(span.start, cut, span.role, span.canonical)
                    )
                    refined.append(
                        TypedSpan(cut, span.end, "suffix", suffix_part)
                    )
                else:
                    refined.append(span)
            spans = refined
        return tuple(spans)

    def build_lemma_spans(
        self,
        word: str,
        compounds: Mapping[str, CompoundSplit],
    ) -> tuple[TypedSpan, ...]:
        """Build typed character spans for a derived/compound word."""
        if word in compounds:
            return self._compound_spans(
                compounds[word],
                self.suffix_cut_for_word(word),
            )
        ps_morphs = self.prefix_suffix.get(word)
        if ps_morphs is not None:
            pref_part, stem_part, suff_part = ps_morphs.split(MORPH_SEPARATOR)
            p_end = len(pref_part)
            s_start = p_end + len(stem_part)
            return (
                TypedSpan(0, p_end, "prefix", pref_part),
                TypedSpan(p_end, s_start, "stem"),
                TypedSpan(s_start, len(word), "suffix", suff_part),
            )
        pref_morphs = self.prefix.get(word)
        if pref_morphs is not None:
            prefix_part, _ = pref_morphs.split(MORPH_SEPARATOR, 1)
            cut = len(prefix_part)
            return (
                TypedSpan(0, cut, "prefix", prefix_part),
                TypedSpan(cut, len(word), "stem"),
            )
        suff_morphs = self.suffix.get(word)
        if suff_morphs is not None:
            stem_part, suffix_part = suff_morphs.split(MORPH_SEPARATOR, 1)
            cut = len(stem_part)
            return (
                TypedSpan(0, cut, "stem"),
                TypedSpan(cut, len(word), "suffix", suffix_part),
            )
        return (TypedSpan(0, len(word), "stem"),)
