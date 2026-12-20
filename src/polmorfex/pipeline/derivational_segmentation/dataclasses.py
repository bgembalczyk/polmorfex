"""Dataclasses of the ``derivational_segmentation`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.paths import (
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
)

if TYPE_CHECKING:
    from collections import Counter, defaultdict

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.core.io import SampledTsvWriter
    from polmorfex.core.morphology import Split, SplitReason


@dataclass(slots=True)
class CutSets:
    """Cut positions and source masks collected for the word pairs."""

    all_words: set[str]
    direct_prefix: defaultdict[str, set[int]]
    direct_suffix: defaultdict[str, set[int]]
    base_end: defaultdict[str, set[int]]
    wfn_bases: set[str]
    word_sources: defaultdict[str, int]
    direct_sources: defaultdict[str, int]
    base_sources: defaultdict[str, int]


@dataclass(frozen=True, slots=True)
class Pair:
    """A word pair with its morpheme, split and sources."""

    word: str
    base: str
    relation: str
    morpheme: str
    affix_type: str
    split: Split | SplitReason
    sources: int


@dataclass(slots=True)
class SortContext:
    """Tables and counters the word sorting writes to."""

    tables: dict[str, SampledTsvWriter]
    morph_counts: dict[str, Counter[str]]
    morph_sources: dict[str, dict[str, int]]
    sample_modulus: int
    out: SortedOutputs

    def record_morph(self, name: str, morph: str, sources: int) -> None:
        """Count ``morph`` and merge its ``sources``."""
        self.morph_counts[name][morph] += 1
        masks = self.morph_sources[name]
        masks[morph] = masks.get(morph, 0) | sources


@dataclass(slots=True)
class SortedOutputs:
    """Rows collected while sorting words into the outputs."""

    several: list[str]
    uncut: list[str]
    ambiguous: list[str]
    ambiguous_reasons: Counter[str]


@dataclass(frozen=True, slots=True)
class DeferredSummaries:
    """Summaries of the deferred and uncut output tables."""

    several: dict[str, object]
    ambiguous: dict[str, object]
    wfn_bases: dict[str, object]
    uncut: dict[str, object]


@dataclass(frozen=True, slots=True)
class SegmentationCounts:
    """Word counts shared by ``SUMMARY.yaml`` and the stage result."""

    segmented: dict[str, int]
    linguistic: dict[str, int]
    ambiguous_cuts: dict[str, int]
    words_with_several_cuts: int
    words_with_no_cut: int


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


@dataclass(frozen=True, slots=True)
class DerivationalSegmentationOptions:
    """Paths and sampling parameters for derivational segmentation."""

    word_relations_dir: Path = DEFAULT_WORD_RELATIONS_DIR
    output_dir: Path = DEFAULT_DERIVATIONAL_SEG_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    sample_modulus: int = SAMPLE_MODULUS
    alternation_sample_modulus: int = SAMPLE_MODULUS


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
