"""Dataclasses of the ``derivational_segmentation`` stage."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.io import read_columns
from polmorfex.core.morphology import (
    MORPH_SEPARATOR,
    SplitReason,
    split_prefix,
    split_suffix,
)
from polmorfex.core.paths import (
    AMBIGUOUS_FILENAME,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
    DERIVATIONS_FILENAME,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import SourceFlag, mask_from_csv

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.core.io import SampledTsvWriter
    from polmorfex.core.morphology import Split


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

    @classmethod
    def from_table(
        cls,
        path: Path,
        relation: str,
        sources_column: str,
    ) -> Iterator[Pair]:
        """Yield pairs from ``path`` with their affix split."""
        columns = (
            "word",
            "base_lemma",
            "morpheme",
            "affix_type",
            sources_column,
        )
        for word, base, morpheme, affix_type, sources in read_columns(
            path, columns
        ):
            if affix_type == "suffix":
                split = split_suffix(word, base, morpheme)
            elif affix_type == "prefix":
                split = split_prefix(word, base, morpheme)
            else:
                msg = f"Unsupported affix_type '{affix_type}' in {path}"
                raise ValueError(msg)
            yield cls(
                word,
                base,
                relation,
                morpheme,
                affix_type,
                split,
                mask_from_csv(sources),
            )


@dataclass(slots=True)
class CutSets:
    """Cut positions, source masks and pair counters for word pairs."""

    all_words: set[str] = field(default_factory=set)
    direct_prefix: defaultdict[str, set[int]] = field(
        default_factory=lambda: defaultdict(set)
    )
    direct_suffix: defaultdict[str, set[int]] = field(
        default_factory=lambda: defaultdict(set)
    )
    base_end: defaultdict[str, set[int]] = field(
        default_factory=lambda: defaultdict(set)
    )
    wfn_bases: set[str] = field(default_factory=set)
    word_sources: defaultdict[str, int] = field(
        default_factory=lambda: defaultdict(int)
    )
    direct_sources: defaultdict[str, int] = field(
        default_factory=lambda: defaultdict(int)
    )
    base_sources: defaultdict[str, int] = field(
        default_factory=lambda: defaultdict(int)
    )
    segmented: Counter[str] = field(default_factory=Counter)
    linguistic: Counter[str] = field(default_factory=Counter)

    def record(self, pair: Pair, split: Split) -> None:
        """Record the cuts of ``pair`` in this ``CutSets``."""
        word_cut, base_cut = split
        self.all_words.add(pair.word)
        self.word_sources[pair.word] |= pair.sources
        if pair.sources != SourceFlag.POLISH_WFN:
            self.all_words.add(pair.base)
            self.word_sources[pair.base] |= pair.sources
        else:
            self.wfn_bases.add(pair.base)
        if 0 < word_cut < len(pair.word):
            self.direct_sources[pair.word] |= pair.sources
            if pair.affix_type == "prefix":
                self.direct_prefix[pair.word].add(word_cut)
            else:
                self.direct_suffix[pair.word].add(word_cut)
        if 0 < base_cut < len(pair.base):
            self.base_end[pair.base].add(base_cut)
            self.base_sources[pair.base] |= pair.sources

    @classmethod
    def collect(
        cls,
        opts: DerivationalSegmentationOptions,
        alternations: SampledTsvWriter,
    ) -> CutSets:
        """Collect cuts for pairs; unsplittable go to alternations."""
        cut_sets = cls()
        sources = (
            Pair.from_table(
                opts.word_relations_dir / DERIVATIONS_FILENAME,
                "derivation",
                "sources",
            ),
            Pair.from_table(
                opts.word_relations_dir / AMBIGUOUS_FILENAME,
                "ambiguous",
                "derivation_sources",
            ),
        )
        for pairs in sources:
            for pair in pairs:
                split = pair.split
                if (
                    MORPH_SEPARATOR in pair.word
                    or MORPH_SEPARATOR in pair.base
                ):
                    split = SplitReason.PLUS_IN_WORD
                if isinstance(split, SplitReason):
                    cut_sets.linguistic[split.value] += 1
                    alternations.write(
                        (
                            pair.word,
                            pair.base,
                            pair.relation,
                            pair.morpheme,
                            pair.affix_type,
                            split.value,
                        ),
                        sources=pair.sources,
                        sampled=in_canary_sample(
                            pair.word, opts.alternation_sample_modulus
                        ),
                    )
                    continue
                cut_sets.segmented[pair.relation] += 1
                cut_sets.record(pair, split)
        return cut_sets

    def wfn_only_bases(self) -> list[str]:
        """Return sorted WFN-only bases that never appear in cuts."""
        return sorted(self.wfn_bases - self.all_words)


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
