"""Named tuples of the ``morph_inventory`` loading results."""

from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_stats import (
        DerivationalSplits,
        DerivPosIndex,
        TypedSpan,
    )
    from polmorfex.pipeline.types import CompoundSplit


class DerivationMetadata(NamedTuple):
    """Derivation sources and target parts of speech per word."""

    deriv_sources: dict[str, int]
    deriv_pos: DerivPosIndex
    word_target_pos: dict[str, str]


class LoadedSegmentations(NamedTuple):
    """Derivational splits, compounds, lemma spans and cut masks."""

    deriv_splits: DerivationalSplits
    no_cut_words: set[str]
    compounds: dict[str, CompoundSplit]
    lemma_spans: dict[str, tuple[TypedSpan, ...]]
    cut_masks: dict[str, int]
