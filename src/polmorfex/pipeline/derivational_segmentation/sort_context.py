"""The ``SortContext`` class."""

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.io import TsvSampling, write_count_table
from polmorfex.core.morphology import MORPH_SEPARATOR, render_cuts
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import format_sources
from polmorfex.pipeline.derivational_segmentation.constants import MORPH_LISTS
from polmorfex.pipeline.derivational_segmentation.sorted_outputs import (
    SortedOutputs,
)

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.core.io import SampledTsvWriter
    from polmorfex.pipeline.derivational_segmentation.cut_sets import CutSets


@dataclass(slots=True)
class SortContext:
    """Tables and counters the word sorting writes to."""

    tables: dict[str, SampledTsvWriter]
    morph_counts: dict[str, Counter[str]]
    morph_sources: dict[str, dict[str, int]]
    sample_modulus: int
    out: SortedOutputs

    @classmethod
    def create(
        cls,
        tables: dict[str, SampledTsvWriter],
        sample_modulus: int,
    ) -> SortContext:
        """Create an empty ``SortContext`` for ``tables``."""
        return cls(
            tables=tables,
            morph_counts={name: Counter() for name in MORPH_LISTS},
            morph_sources={name: {} for name in MORPH_LISTS},
            sample_modulus=sample_modulus,
            out=SortedOutputs(),
        )

    def record_morph(self, name: str, morph: str, sources: int) -> None:
        """Count ``morph`` and merge its ``sources``."""
        self.morph_counts[name][morph] += 1
        masks = self.morph_sources[name]
        masks[morph] = masks.get(morph, 0) | sources

    def classify_direct_word(
        self,
        word: str,
        prefs: set[int],
        suffs: set[int],
        sources: int,
    ) -> None:
        """Sort a word with direct cuts into its output lists."""
        source_text = format_sources(sources)
        if len(prefs) > 1:
            morphs = render_cuts(word, prefs | suffs)
            self.out.ambiguous.append(
                f"{word}\t{morphs}\tmultiple_prefix_cuts\t{source_text}"
            )
            self.out.ambiguous_reasons["multiple_prefix_cuts"] += 1
            return
        if len(suffs) > 1:
            morphs = render_cuts(word, prefs | suffs)
            self.out.several.append(f"{word}\t{morphs}\t{source_text}")
            return
        if len(prefs) == 1 and not suffs:
            morphs = render_cuts(word, prefs)
            self.tables["prefix"].write(
                (word, morphs, source_text),
                sampled=in_canary_sample(word, self.sample_modulus),
            )
            head, tail = morphs.split(MORPH_SEPARATOR)
            self.record_morph("prefixes", head, sources)
            self.record_morph("stems", tail, sources)
            return
        if len(suffs) == 1 and not prefs:
            morphs = render_cuts(word, suffs)
            self.tables["suffix"].write(
                (word, morphs, source_text),
                sampled=in_canary_sample(word, self.sample_modulus),
            )
            head, tail = morphs.split(MORPH_SEPARATOR)
            self.record_morph("stems", head, sources)
            self.record_morph("suffixes", tail, sources)
            return
        p_cut = next(iter(prefs))
        s_cut = next(iter(suffs))
        if p_cut >= s_cut:
            morphs = render_cuts(word, prefs | suffs)
            self.out.ambiguous.append(
                f"{word}\t{morphs}\toverlapping_affixes\t{source_text}"
            )
            self.out.ambiguous_reasons["overlapping_affixes"] += 1
            return
        morphs = render_cuts(word, {p_cut, s_cut})
        self.tables["prefix_suffix"].write(
            (word, morphs, source_text),
            sampled=in_canary_sample(word, self.sample_modulus),
        )
        pref_part, stem_part, suff_part = morphs.split(MORPH_SEPARATOR)
        self.record_morph("prefixes", pref_part, sources)
        self.record_morph("stems", stem_part, sources)
        self.record_morph("suffixes", suff_part, sources)

    def sort_words(self, cut_sets: CutSets) -> SortedOutputs:
        """Route every word of ``cut_sets`` to its output table."""
        for word in sorted(cut_sets.all_words):
            prefs = cut_sets.direct_prefix.get(word, set())
            suffs = cut_sets.direct_suffix.get(word, set())
            if prefs or suffs:
                self.classify_direct_word(
                    word, prefs, suffs, cut_sets.direct_sources[word]
                )
                continue
            bases = cut_sets.base_end.get(word, set())
            sources = cut_sets.base_sources[word]
            if not bases:
                self.out.uncut.append(
                    f"{word}\t{format_sources(cut_sets.word_sources[word])}"
                )
            elif len(bases) == 1:
                morphs = render_cuts(word, bases)
                self.tables["suffix"].write(
                    (word, morphs, format_sources(sources)),
                    sampled=in_canary_sample(word, self.sample_modulus),
                )
                head, tail = morphs.split(MORPH_SEPARATOR)
                self.record_morph("stems", head, sources)
                self.record_morph("suffixes", tail, sources)
            else:
                morphs = render_cuts(word, bases)
                self.out.ambiguous.append(
                    f"{word}\t{morphs}\tmultiple_base_cuts\t"
                    f"{format_sources(sources)}"
                )
                self.out.ambiguous_reasons["multiple_base_cuts"] += 1
        return self.out

    def write_morph_tables(
        self, out: Path, public_sources: int
    ) -> dict[str, dict[str, object]]:
        """Write morph count tables and return their summaries."""
        sampling = TsvSampling(public_sources, self.sample_modulus)
        return {
            name: write_count_table(
                out,
                out / f"{name}.tsv",
                counts,
                self.morph_sources[name],
                sampling,
            )
            for name, counts in self.morph_counts.items()
        }
