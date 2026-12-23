"""The ``SegmentationCounts`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.pipeline.derivational_segmentation.cut_sets import CutSets
    from polmorfex.pipeline.derivational_segmentation.sorted_outputs import (
        SortedOutputs,
    )


@dataclass(frozen=True, slots=True)
class SegmentationCounts:
    """Word counts shared by ``SUMMARY.yaml`` and the stage result."""

    segmented: dict[str, int]
    linguistic: dict[str, int]
    ambiguous_cuts: dict[str, int]
    words_with_several_cuts: int
    words_with_no_cut: int

    @classmethod
    def from_outputs(
        cls, cut_sets: CutSets, sorted_out: SortedOutputs
    ) -> SegmentationCounts:
        """Build counts from ``cut_sets`` and ``sorted_out``."""
        return cls(
            segmented=dict(cut_sets.segmented),
            linguistic=dict(sorted(cut_sets.linguistic.items())),
            ambiguous_cuts=dict(sorted(sorted_out.ambiguous_reasons.items())),
            words_with_several_cuts=len(sorted_out.several),
            words_with_no_cut=len(sorted_out.uncut),
        )

    def summary_fields(self) -> dict[str, object]:
        """Return count sections for ``SUMMARY.yaml``."""
        return {
            "pairs_used": dict(self.segmented),
            "linguistic": {
                "alternations": dict(self.linguistic),
                "ambiguous_cuts": dict(self.ambiguous_cuts),
            },
            "words_with_several_cuts": self.words_with_several_cuts,
            "words_with_no_cut": self.words_with_no_cut,
        }
