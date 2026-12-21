"""Functions of the ``morph_stats`` stage."""

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.pipeline.morph_stats.constants import ROLE_ORDER
from polmorfex.pipeline.morph_stats.dataclasses import MorphPiece, TypedSpan


def clip_spans(
    text: str,
    spans: tuple[TypedSpan, ...],
    *,
    propagated: bool,
) -> list[MorphPiece]:
    """Clip a lemma's typed spans to ``text`` (an inflectional stem)."""
    limit = len(text)
    pieces: list[MorphPiece] = []
    for span in spans:
        if span.start >= limit:
            break
        end = min(span.end, limit)
        surface = text[span.start : end]
        if span.role == "suffix":
            is_clipped = end < span.end
            origin = (
                "derivational_clipped"
                if is_clipped
                else ("propagated" if propagated else "derivational")
            )
            pieces.append(
                MorphPiece(
                    morph=surface,
                    role="suffix",
                    origin=origin,
                    canonical=span.canonical or surface,
                )
            )
        elif span.role == "prefix":
            origin = "propagated" if propagated else "derivational"
            pieces.append(
                MorphPiece(
                    morph=surface,
                    role="prefix",
                    origin=origin,
                    canonical=span.canonical or surface,
                )
            )
        else:
            pieces.append(MorphPiece(morph=surface, role=span.role))
    return pieces


def other_roles(
    morph: str,
    own_role: str,
    role_sets: dict[str, set[str]],
) -> str:
    """List the other roles ``morph`` plays, as a cell."""
    others = [
        role
        for role in ROLE_ORDER
        if role != own_role and morph in role_sets[role]
    ]
    return ",".join(others) if others else EMPTY_CELL
