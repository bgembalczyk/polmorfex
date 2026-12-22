"""Dataclasses of the ``morph_stats`` stage."""

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.morphology import MORPH_SEPARATOR
from polmorfex.pipeline.morph_stats.counters import format_counter

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from polmorfex.pipeline.types import CompoundSplit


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


@dataclass(frozen=True, slots=True)
class MorphPiece:
    """Single typed morph segment in a decomposed word."""

    morph: str
    role: str
    origin: str = ""
    canonical: str = ""


@dataclass(frozen=True, slots=True)
class TypedSpan:
    """Character span inside a base lemma with its morph role."""

    start: int
    end: int
    role: str
    canonical: str = ""

    def clip_to(self, text: str, *, propagated: bool) -> MorphPiece | None:
        """Clip this span to ``text``, building its single morph piece.

        Returns ``None`` if the span starts past the end of ``text``.
        Keeps the canonical form of suffix and prefix pieces and the
        character boundaries of the cut.
        """
        limit = len(text)
        if self.start >= limit:
            return None
        end = min(self.end, limit)
        surface = text[self.start : end]
        if self.role == "suffix":
            is_clipped = end < self.end
            origin = (
                "derivational_clipped"
                if is_clipped
                else ("propagated" if propagated else "derivational")
            )
            return MorphPiece(
                morph=surface,
                role="suffix",
                origin=origin,
                canonical=self.canonical or surface,
            )
        if self.role == "prefix":
            origin = "propagated" if propagated else "derivational"
            return MorphPiece(
                morph=surface,
                role="prefix",
                origin=origin,
                canonical=self.canonical or surface,
            )
        return MorphPiece(morph=surface, role=self.role)


@dataclass(frozen=True, slots=True)
class WrittenMorphTables:
    """What writing the morph tables left for the stage summary."""

    tables: dict[str, dict[str, object]]
    inventory: dict[str, object]
    multi_role_morphs: int
