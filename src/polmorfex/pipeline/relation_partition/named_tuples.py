"""Named tuples of the ``relation_partition`` stage."""

from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from polmorfex.core.types import Pair
    from polmorfex.pipeline.relation_partition.qualified_split import (
        QualifiedSplit,
    )
    from polmorfex.pipeline.types import Derivations, PairMasks


class DeferredRow(NamedTuple):
    """A pair that is set aside because its annotations conflict."""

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


class SourceConflictResolution(NamedTuple):
    """Result of dropping source-conflicting pairs on one word."""

    remaining: PairMasks
    removed_nkjp: PairMasks
    removed_polimorf: PairMasks


class DerivationPartition(NamedTuple):
    """Result of splitting derivations into kept and deferred rows."""

    only_derivations: Derivations
    ambiguous: dict[Pair, tuple[int, int, set[DerivMeta]]]
    deferred_morph: list[DeferredRow]
    deferred_pos: list[DeferredRow]


class ParticipleChainResolution(NamedTuple):
    """Result of promoting participle and gerund chains."""

    promoted: PairMasks
    remaining: PairMasks
    removed_shortcuts: PairMasks


class KorbaArchaicSplit(NamedTuple):
    """Result of splitting off the pairs that only KORBA lists."""

    contemporary: PairMasks
    korba_only: PairMasks


class ContemporaryInflSplit(NamedTuple):
    """Result of splitting pairs into common, proper and identity."""

    common: PairMasks
    proper_name: PairMasks
    identity_forms: dict[str, int]
    identity_pos: dict[str, str]


class LemmaCountSplit(NamedTuple):
    """Result of splitting pairs by the number of their lemmas."""

    single_lemma: PairMasks
    multi_lemma: PairMasks


class MultiLemmaPromotion(NamedTuple):
    """Result of promoting the pairs of several lemmas."""

    qualifier: QualifiedSplit
    multi_lemma: PairMasks
    removed_shortcuts: PairMasks


class ProperNameSplit(NamedTuple):
    """Result of splitting proper names into active and deferred."""

    active: PairMasks
    deferred: PairMasks
