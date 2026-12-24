"""The ``DerivationalSegmentationResult`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.pipeline.stage_result import StageResult

if TYPE_CHECKING:
    from pathlib import Path

    from .segmentation_context import SegmentationContext


@dataclass(frozen=True, slots=True)
class DerivationalSegmentationResult(StageResult):
    """Summary of a completed derivational segmentation."""

    prefixes_path: Path
    suffixes_path: Path
    prefix_suffix_path: Path
    prefix_words: int
    suffix_words: int
    prefix_suffix_words: int
    segmented: dict[str, int]
    linguistic: dict[str, int]
    ambiguous_cuts: dict[str, int]
    words_with_several_cuts: int
    words_with_no_cut: int
    morphs: dict[str, int]

    @classmethod
    def from_run(
        cls, ctx: SegmentationContext, elapsed_seconds: float
    ) -> DerivationalSegmentationResult:
        """Build the stage result from the shared run context."""
        counts = ctx.counts
        tables = ctx.tables
        return cls(
            prefixes_path=tables["prefix"].path,
            suffixes_path=tables["suffix"].path,
            prefix_suffix_path=tables["prefix_suffix"].path,
            summary_path=ctx.summary_path,
            prefix_words=tables["prefix"].rows,
            suffix_words=tables["suffix"].rows,
            prefix_suffix_words=tables["prefix_suffix"].rows,
            segmented=dict(counts.segmented),
            linguistic=dict(counts.linguistic),
            ambiguous_cuts=dict(counts.ambiguous_cuts),
            words_with_several_cuts=counts.words_with_several_cuts,
            words_with_no_cut=counts.words_with_no_cut,
            morphs={
                name: len(freqs) for name, freqs in ctx.morph_counts.items()
            },
            elapsed_seconds=elapsed_seconds,
        )
