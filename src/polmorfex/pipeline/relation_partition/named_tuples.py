"""Named tuples of the ``relation_partition`` stage."""

from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from polmorfex.core.morphology import Pair


class DeferredRow(NamedTuple):
    """A pair set aside because its annotations conflict."""

    pair: Pair
    origin: str
    inflection_mask: int
    derivation_mask: int
    metas: set[DerivMeta]


class DerivMeta(NamedTuple):
    """One derivational annotation of a pair."""

    morpheme: str
    affix_type: str
    source_pos: str
    target_pos: str
