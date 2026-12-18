"""The ``DeferredRow`` class."""

from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from polmorfex.core.morphology import (
        Pair,
    )
    from polmorfex.pipeline.relation_partition.deriv_meta import DerivMeta


class DeferredRow(NamedTuple):
    """A pair set aside because its annotations conflict."""

    pair: Pair
    origin: str
    inflection_mask: int
    derivation_mask: int
    metas: set[DerivMeta]
