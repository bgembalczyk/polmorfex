"""Functions of the ``morph_stats`` stage."""

from typing import TYPE_CHECKING

from polmorfex.core.constants import EMPTY_CELL
from polmorfex.pipeline.morph_stats.constants import ROLE_ORDER

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_stats.dataclasses import MorphPiece
    from polmorfex.pipeline.morph_stats.typed_span import TypedSpan


def clip_spans(
    text: str,
    spans: tuple[TypedSpan, ...],
    *,
    propagated: bool,
) -> list[MorphPiece]:
    """Clip a lemma's typed spans to ``text`` (an inflectional stem)."""
    pieces: list[MorphPiece] = []
    for span in spans:
        piece = span.clip_to(text, propagated=propagated)
        if piece is None:
            break
        pieces.append(piece)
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
