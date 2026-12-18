"""The ``_UpstreamContext`` class."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.pipeline.morph_inventory.stream_audit import StreamAudit

if TYPE_CHECKING:
    from polmorfex.pipeline.morph_inventory.types import IdentityMeta
    from polmorfex.pipeline.morph_stats import (
        DerivationalSplits,
        DerivPosIndex,
        TypedSpan,
    )


@dataclass(slots=True)
class UpstreamContext:
    """Data from the earlier stages that the inventory looks up."""

    base_lemma_masks: dict[str, int]
    identity_meta: dict[str, IdentityMeta]
    deriv_sources: dict[str, int]
    deriv_pos: DerivPosIndex
    word_target_pos: dict[str, str]
    deriv_splits: DerivationalSplits
    no_cut_words: set[str]
    compounds: dict[str, tuple[str, str, str]]
    lemma_spans: dict[str, tuple[TypedSpan, ...]]
    # Sources of the cut (or the lack of one) of each segmented word.
    cut_masks: dict[str, int] = field(default_factory=dict)
    audit: StreamAudit = field(default_factory=StreamAudit)
