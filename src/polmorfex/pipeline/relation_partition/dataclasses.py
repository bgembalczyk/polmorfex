"""Dataclasses of the ``relation_partition`` stage."""

from dataclasses import dataclass
from itertools import chain
from typing import TYPE_CHECKING

from polmorfex.core.filters.rules import RemovedRule
from polmorfex.core.morphology import group_pairs_by_word
from polmorfex.readers import InflectionMeta

if TYPE_CHECKING:
    from polmorfex.core.types import Pair
    from polmorfex.pipeline.relation_partition.named_tuples import (
        DeferredRow,
        DerivMeta,
    )
    from polmorfex.pipeline.types import Derivations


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
    derivations: Derivations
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

    @classmethod
    def build(
        cls,
        clean_infl: dict[Pair, int],
        raw_deriv: Derivations,
        infl_meta: dict[Pair, int] | None = None,
    ) -> PartitionedRelations:
        """Split pairs into the Stage 02 tables and queues."""
        # Local import: the stage functions import this module at
        # module level, so a top-level import would be circular.
        from polmorfex.pipeline.relation_partition.functions import (  # noqa: PLC0415
            partition_derivations,
            promote_multi_lemma_infl,
            resolve_source_conflicts,
            split_by_lemma_count,
            split_contemporary_infl,
            split_korba_archaic,
            split_proper_names,
        )

        meta_by_pair = infl_meta if infl_meta is not None else {}
        korba_split = split_korba_archaic(clean_infl)

        overlap = set(korba_split.contemporary) & set(raw_deriv)
        infl_split = split_contemporary_infl(
            korba_split.contemporary, overlap, meta_by_pair
        )
        conflicts = resolve_source_conflicts(infl_split.common)
        lemma_split = split_by_lemma_count(conflicts.remaining)

        derivation_split = partition_derivations(
            korba_split.contemporary, raw_deriv, overlap, meta_by_pair
        )

        active_links = (
            set(lemma_split.single_lemma)
            | set(derivation_split.only_derivations)
            | set(derivation_split.ambiguous)
        )
        promotion = promote_multi_lemma_infl(
            lemma_split.single_lemma,
            lemma_split.multi_lemma,
            active_links,
            meta_by_pair,
        )
        proper_split = split_proper_names(
            infl_split.proper_name, lemma_split.single_lemma
        )

        return cls(
            inflections=lemma_split.single_lemma,
            proper_name_inflections=proper_split.active,
            identity_forms=infl_split.identity_forms,
            identity_pos=infl_split.identity_pos,
            derivations=derivation_split.only_derivations,
            ambiguous=derivation_split.ambiguous,
            deferred_morph=derivation_split.deferred_morph,
            deferred_pos=derivation_split.deferred_pos,
            deferred_proper_name_infl=proper_split.deferred,
            deferred_archaic_infl={
                **promotion.qualifier.archaic,
                **korba_split.korba_only,
            },
            deferred_dialect_infl=promotion.qualifier.dialect,
            deferred_rare_infl=promotion.qualifier.rare,
            deferred_polimorf_conflicts=conflicts.removed_polimorf,
            deferred_multi_lemma_infl=promotion.multi_lemma,
            removed_nkjp_conflicts=conflicts.removed_nkjp,
            removed_participle_gerund_shortcuts=(promotion.removed_shortcuts),
        )

    def related_words(self) -> set[str]:
        """Return words taking part in any non-identity relation."""
        pairs = chain(
            self.inflections,
            self.proper_name_inflections,
            self.deferred_proper_name_infl,
            self.deferred_archaic_infl,
            self.deferred_dialect_infl,
            self.deferred_rare_infl,
            self.deferred_polimorf_conflicts,
            self.deferred_multi_lemma_infl,
            self.derivations,
            self.ambiguous,
            (row.pair for row in self.deferred_morph),
            (row.pair for row in self.deferred_pos),
        )
        return set(chain.from_iterable(pairs))

    def removed_rules(self) -> list[RemovedRule[Pair]]:
        """Describe the pairs the partition took out of the tables."""
        return [
            RemovedRule(
                "nkjp1m_only_conflict",
                "Exclude NKJP1M-only inflectional pairs conflicting with a "
                "dictionary source on the same word.",
                sorted(self.removed_nkjp_conflicts.items()),
            ),
            RemovedRule(
                "participle_gerund_shortcut",
                "Exclude direct verb->form participle/gerund shortcuts when "
                "an unambiguous intermediate lemma exists in Stage 02.",
                sorted(self.removed_participle_gerund_shortcuts.items()),
            ),
        ]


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
