"""The ``SegmentationContext`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import DERIVATIONAL_SEG_DIRNAME
from polmorfex.pipeline.derivational_segmentation.constants import (
    STAGE_DESCRIPTION,
)

if TYPE_CHECKING:
    from collections import Counter
    from pathlib import Path

    from polmorfex.core.io import SampledTsvWriter

    from .deferred_summaries import DeferredSummaries
    from .segmentation_counts import SegmentationCounts


@dataclass(frozen=True, slots=True)
class SegmentationContext:
    """State of a run shared by the summary and result builders."""

    out: Path
    summary_path: Path
    tables: dict[str, SampledTsvWriter]
    alternations: SampledTsvWriter
    wfn_bases: list[str]
    deferred: DeferredSummaries
    morph_counts: dict[str, Counter[str]]
    morph_summaries: dict[str, dict[str, object]]
    interfixes_summary: dict[str, object]
    counts: SegmentationCounts

    def summary(self) -> dict[str, object]:
        """Build the ``SUMMARY.yaml`` mapping for the stage."""
        return {
            "stage": DERIVATIONAL_SEG_DIRNAME,
            "description": STAGE_DESCRIPTION,
            "words": {
                affix_type: table.rows
                for affix_type, table in self.tables.items()
            },
            **self.counts.summary_fields(),
            "wfn_only_bases": len(self.wfn_bases),
            "tables": {
                "prefix_segmentations": self.tables["prefix"].summary(
                    self.out
                ),
                "suffix_segmentations": self.tables["suffix"].summary(
                    self.out
                ),
                "prefix_suffix_segmentations": self.tables[
                    "prefix_suffix"
                ].summary(self.out),
                "alternations": self.alternations.summary(self.out),
                **self.deferred.summary_tables(),
                **self.morph_summaries,
                "interfixes": self.interfixes_summary,
            },
        }
