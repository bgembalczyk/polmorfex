"""Named tuples of the ``typed_segments`` storage."""

from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_stats import MorphPiece


class TypedSegmentRow(NamedTuple):
    """One segmented analysis passed from Stage 03d to Stage 04."""

    word: str
    base_lemma: str
    analysis_source: str
    is_citation: bool
    proper: bool
    pos: str
    source_mask: int
    nkjp1m_freq: int
    tags: str
    zero_ending: bool
    has_infl_prefix: bool
    segments: tuple[MorphPiece, ...]
