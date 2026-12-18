"""The ``DerivationalSegmentationResult`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class DerivationalSegmentationResult:
    """Summary of a completed derivational segmentation."""

    prefixes_path: Path
    suffixes_path: Path
    prefix_suffix_path: Path
    summary_path: Path
    prefix_words: int
    suffix_words: int
    prefix_suffix_words: int
    segmented: dict[str, int]
    linguistic: dict[str, int]
    ambiguous_cuts: dict[str, int]
    words_with_several_cuts: int
    words_with_no_cut: int
    morphs: dict[str, int]
    elapsed_seconds: float
