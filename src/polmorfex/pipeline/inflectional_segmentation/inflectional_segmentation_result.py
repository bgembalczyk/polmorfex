"""The ``InflectionalSegmentationResult`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.inflectional_segmentation.build_counters import (
        BuildCounters,
    )
    from polmorfex.pipeline.inflectional_segmentation.output_tables import (
        OutputTables,
    )


@dataclass(frozen=True, slots=True)
class InflectionalSegmentationResult:
    """Summary of a completed inflectional segmentation."""

    segmentations_path: Path
    proper_segmentations_path: Path
    propagated_path: Path
    adverbs_path: Path
    uninflected_path: Path
    alternations_path: Path
    non_alpha_path: Path
    removed_urls_path: Path
    summary_path: Path
    clean_rows: int
    proper_clean_rows: int
    citation_rows: int
    prefixed_rows: int
    separated_rows: int
    clitic_rows: int
    zero_ending_rows: int
    propagated_rows: int
    adverb_rows: int
    uninflected_rows: int
    non_alpha_rows: int
    removed_url_rows: int
    linguistic: dict[str, int]
    prefixes: dict[str, int]
    separators: dict[str, int]
    clitics: dict[str, int]
    unique_stems: int
    unique_endings: int
    elapsed_seconds: float

    @classmethod
    def from_run(
        cls,
        tables: OutputTables,
        counters: BuildCounters,
        removed_urls_path: Path,
        summary_path: Path,
        elapsed_seconds: float,
    ) -> InflectionalSegmentationResult:
        """Assemble the result of a completed segmentation."""
        return cls(
            segmentations_path=tables.segmentations.path,
            proper_segmentations_path=tables.proper_segmentations.path,
            propagated_path=tables.propagated.path,
            adverbs_path=tables.adverbs.path,
            uninflected_path=tables.uninflected.path,
            alternations_path=tables.alternations.path,
            non_alpha_path=tables.non_alpha.path,
            removed_urls_path=removed_urls_path,
            summary_path=summary_path,
            clean_rows=tables.segmentations.rows,
            proper_clean_rows=tables.proper_segmentations.rows,
            citation_rows=counters.citation,
            prefixed_rows=counters.prefixed,
            separated_rows=counters.separated,
            clitic_rows=counters.clitic_rows,
            zero_ending_rows=counters.zero_ending,
            propagated_rows=tables.propagated.rows,
            adverb_rows=tables.adverbs.rows,
            uninflected_rows=tables.uninflected.rows,
            non_alpha_rows=tables.non_alpha.rows,
            removed_url_rows=len(counters.removed_urls),
            linguistic=dict(sorted(counters.linguistic.items())),
            prefixes=dict(sorted(counters.prefixes.items())),
            separators=dict(sorted(counters.separators.items())),
            clitics=dict(sorted(counters.clitics.items())),
            unique_stems=len(counters.stems),
            unique_endings=len(counters.endings),
            elapsed_seconds=elapsed_seconds,
        )
