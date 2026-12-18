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
from polmorfex.pipeline.derivational_segmentation.cut_sets import (
    CutSets,
)
from polmorfex.pipeline.derivational_segmentation.functions import (
    affixed_pairs,
    classify_direct_word,
    collect_cuts,
    record_cuts,
    segment_derivations,
    sort_words,
)
from polmorfex.pipeline.derivational_segmentation.options import (
    DerivationalSegmentationOptions,
)
from polmorfex.pipeline.derivational_segmentation.pair import (
    Pair,
)
from polmorfex.pipeline.derivational_segmentation.result import (
    DerivationalSegmentationResult,
)
from polmorfex.pipeline.derivational_segmentation.sort_context import (
    SortContext,
)
from polmorfex.pipeline.derivational_segmentation.sorted_outputs import (
    SortedOutputs,
)

__all__ = [
    "AMBIGUOUS_CUT_COLUMNS",
    "COLUMNS",
    "DEFERRED_COLUMNS",
    "MORPH_LISTS",
    "TABLE_FILENAMES",
    "CutSets",
    "DerivationalSegmentationOptions",
    "DerivationalSegmentationResult",
    "Pair",
    "SortContext",
    "SortedOutputs",
    "affixed_pairs",
    "classify_direct_word",
    "collect_cuts",
    "record_cuts",
    "segment_derivations",
    "sort_words",
]
