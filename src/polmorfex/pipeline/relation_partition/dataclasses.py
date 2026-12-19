"""Dataclasses of the ``relation_partition`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.core.morphology import Pair
    from polmorfex.pipeline.relation_partition.named_tuples import (
        DeferredRow,
        DerivMeta,
    )


@dataclass(slots=True)
class PartitionedRelations:
    """Disjoint Stage 02 tables and deferred queues."""

    inflections: dict[Pair, int]
    proper_name_inflections: dict[Pair, int]
    identity_forms: dict[str, int]
    identity_pos: dict[str, str]
    derivations: dict[Pair, tuple[int, set[DerivMeta]]]
    ambiguous: dict[Pair, tuple[int, int, set[DerivMeta]]]
    deferred_morph: list[DeferredRow]
    deferred_pos: list[DeferredRow]
    deferred_proper_name_infl: dict[Pair, int]
    deferred_archaic_infl: dict[Pair, int]
    deferred_dialect_infl: dict[Pair, int]
    deferred_rare_infl: dict[Pair, int]
    deferred_polimorf_conflicts: dict[Pair, int]
    deferred_multi_lemma_infl: dict[Pair, int]
    removed_nkjp_conflicts: dict[Pair, int]
    removed_participle_gerund_shortcuts: dict[Pair, int]


@dataclass(slots=True)
class QualifiedSplit:
    """Pairs split by the qualifier of their inflections."""

    promoted: dict[Pair, int]
    remaining: dict[Pair, int]
    archaic: dict[Pair, int]
    dialect: dict[Pair, int]
    rare: dict[Pair, int]
