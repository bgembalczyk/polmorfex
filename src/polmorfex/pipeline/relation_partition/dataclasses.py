"""Dataclasses of the ``relation_partition`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.morphology import group_pairs_by_word
from polmorfex.readers import InflectionMeta

if TYPE_CHECKING:
    from polmorfex.core.morphology import Pair
    from polmorfex.pipeline.relation_partition.named_tuples import (
        DeferredRow,
        DerivMeta,
    )


def qualifier_bucket(meta: int) -> str | None:
    """Return the qualifier bucket of ``meta``, if any."""
    if meta & InflectionMeta.HAS_UNQUALIFIED:
        return None
    if meta & InflectionMeta.HAS_QUAL_ARCHAIC:
        return "archaic"
    if meta & InflectionMeta.HAS_QUAL_DIALECT:
        return "dialect"
    if meta & InflectionMeta.HAS_QUAL_RARE:
        return "rare"
    return None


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

    @classmethod
    def resolve(
        cls,
        multi_lemma_infl: dict[Pair, int],
        meta_by_pair: dict[Pair, int],
    ) -> QualifiedSplit:
        """Defer qualified pairs conflicting with modern ones."""
        by_word = group_pairs_by_word(multi_lemma_infl)

        promoted: dict[Pair, int] = {}
        remaining: dict[Pair, int] = {}
        buckets: dict[str, dict[Pair, int]] = {
            "archaic": {},
            "dialect": {},
            "rare": {},
        }

        for entries in by_word.values():
            unqualified: list[tuple[Pair, int]] = []
            qualified: list[tuple[Pair, int, str]] = []
            for pair, mask in entries:
                bucket = qualifier_bucket(meta_by_pair.get(pair, 0))
                if bucket is None:
                    unqualified.append((pair, mask))
                else:
                    qualified.append((pair, mask, bucket))
            if not unqualified or not qualified:
                remaining.update(entries)
                continue
            for pair, mask, bucket in qualified:
                buckets[bucket][pair] = mask
            if len(unqualified) == 1:
                pair, mask = unqualified[0]
                promoted[pair] = mask
            else:
                remaining.update(unqualified)

        return cls(
            promoted=promoted,
            remaining=remaining,
            archaic=buckets["archaic"],
            dialect=buckets["dialect"],
            rare=buckets["rare"],
        )
