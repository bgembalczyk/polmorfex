"""The ``InflectionalSegmentationResult`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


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
