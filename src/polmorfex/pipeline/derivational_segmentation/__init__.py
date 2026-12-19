"""Split derivational pairs with a known affix into morphs.

Only ``derivations.tsv`` and ``ambiguous.tsv`` are used: they name the
affix, so stem alternations can be detected. Inflectional pairs are left
out until their alternations can be detected too.

Every word gets one row. Direct cuts on the derived word itself
(``prefix`` or ``suffix``) take priority over reverse ``base_end`` cuts
projected back from child derivations:

- One direct prefix cut -> ``prefix_segmentations.tsv``.
- One direct suffix cut (or, when a word has no direct cuts, a single
  reverse ``base_end`` cut) -> ``suffix_segmentations.tsv``.
- One direct prefix cut and one non-overlapping direct suffix cut ->
  ``prefix_suffix_segmentations.tsv``.
- Multiple direct suffix cuts -> ``deferred/several_cuts.tsv``.
- Multiple reverse ``base_end`` cuts with no direct cut, multiple
  direct prefix cuts, or overlapping affixes ->
  ``linguistic/ambiguous_cuts.tsv`` (alongside stem/prefix alternations
  in ``linguistic/alternations.tsv``).
- Words with no cut -> ``no_cut.tsv``.

A Polish WFN link names no affix of the base. An uncut base known only
from such links goes to ``deferred/wfn_only_bases.tsv`` instead.
"""

from polmorfex.pipeline.derivational_segmentation.constants import (
    AMBIGUOUS_CUT_COLUMNS,
    COLUMNS,
    DEFERRED_COLUMNS,
    MORPH_LISTS,
    TABLE_FILENAMES,
)
from polmorfex.pipeline.derivational_segmentation.dataclasses import (
    CutSets,
    DeferredSummaries,
    DerivationalSegmentationOptions,
    DerivationalSegmentationResult,
    Pair,
    SegmentationContext,
    SegmentationCounts,
    SortContext,
    SortedOutputs,
)
from polmorfex.pipeline.derivational_segmentation.functions import (
    affixed_pairs,
    classify_direct_word,
    collect_cuts,
    open_segmentation_tables,
    record_cuts,
    segment_derivations,
    segmentation_result,
    segmentation_summary,
    sort_words,
)

__all__ = [
    "AMBIGUOUS_CUT_COLUMNS",
    "COLUMNS",
    "DEFERRED_COLUMNS",
    "MORPH_LISTS",
    "TABLE_FILENAMES",
    "CutSets",
    "DeferredSummaries",
    "DerivationalSegmentationOptions",
    "DerivationalSegmentationResult",
    "Pair",
    "SegmentationContext",
    "SegmentationCounts",
    "SortContext",
    "SortedOutputs",
    "affixed_pairs",
    "classify_direct_word",
    "collect_cuts",
    "open_segmentation_tables",
    "record_cuts",
    "segment_derivations",
    "segmentation_result",
    "segmentation_summary",
    "sort_words",
]
