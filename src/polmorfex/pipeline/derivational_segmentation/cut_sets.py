"""The ``CutSets`` class."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.core.morphology import MORPH_SEPARATOR, SplitReason
from polmorfex.core.paths import AMBIGUOUS_FILENAME, DERIVATIONS_FILENAME
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import SourceFlag
from polmorfex.pipeline.derivational_segmentation.pair import Pair

if TYPE_CHECKING:
    from polmorfex.core.io import SampledTsvWriter
    from polmorfex.core.types import Split
    from polmorfex.pipeline.derivational_segmentation.dataclasses import (
        DerivationalSegmentationOptions,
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
