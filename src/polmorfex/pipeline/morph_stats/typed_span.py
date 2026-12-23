"""The ``TypedSpan`` class."""

from dataclasses import dataclass

from polmorfex.pipeline.morph_stats.dataclasses import MorphPiece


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
