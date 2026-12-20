"""Dataclasses of the ``derivational_segmentation`` stage."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.io import (
    TsvSampling,
    read_columns,
    write_count_table,
    write_tsv_summary,
)
from polmorfex.core.morphology import (
    MORPH_SEPARATOR,
    SplitReason,
    render_cuts,
    split_prefix,
    split_suffix,
)
from polmorfex.core.paths import (
    AMBIGUOUS_FILENAME,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
    DERIVATIONAL_SEG_DIRNAME,
    DERIVATIONS_FILENAME,
    NO_CUT_FILENAME,
)
from polmorfex.core.sampling import in_canary_sample
from polmorfex.core.source_flags import (
    SourceFlag,
    format_sources,
    mask_from_csv,
)
from polmorfex.pipeline.derivational_segmentation.constants import (
    AMBIGUOUS_CUT_COLUMNS,
    COLUMNS,
    MORPH_LISTS,
    STAGE_DESCRIPTION,
)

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
class SortedOutputs:
    """Rows collected while sorting words into the outputs."""

    several: list[str] = field(default_factory=list)
    uncut: list[str] = field(default_factory=list)
    ambiguous: list[str] = field(default_factory=list)
    ambiguous_reasons: Counter[str] = field(default_factory=Counter)

    def write_several(
        self, out: Path, sampling: TsvSampling
    ) -> dict[str, object]:
        """Write ``deferred/several_cuts.tsv``; return its summary."""
        return write_tsv_summary(
            out,
            out / "deferred" / "several_cuts.tsv",
            COLUMNS,
            self.several,
            sampling,
        )

    def write_ambiguous(
        self, out: Path, sampling: TsvSampling
    ) -> dict[str, object]:
        """Write ``linguistic/ambiguous_cuts.tsv`` and its summary."""
        return write_tsv_summary(
            out,
            out / "linguistic" / "ambiguous_cuts.tsv",
            AMBIGUOUS_CUT_COLUMNS,
            self.ambiguous,
            sampling,
        )

    def write_uncut(
        self, out: Path, sampling: TsvSampling
    ) -> dict[str, object]:
        """Write ``no_cut.tsv`` and return its summary."""
        return write_tsv_summary(
            out,
            out / NO_CUT_FILENAME,
            ["word", "sources"],
            self.uncut,
            sampling,
        )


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


@dataclass(frozen=True, slots=True)
class DeferredSummaries:
    """Summaries of the deferred and uncut output tables."""

    several: dict[str, object]
    ambiguous: dict[str, object]
    wfn_bases: dict[str, object]
    uncut: dict[str, object]

    @classmethod
    def write(
        cls,
        out: Path,
        sampling: TsvSampling,
        sorted_out: SortedOutputs,
        wfn_bases: list[str],
    ) -> DeferredSummaries:
        """Write deferred, uncut, and WFN tables; return summaries."""
        several = sorted_out.write_several(out, sampling)
        ambiguous = sorted_out.write_ambiguous(out, sampling)
        wfn_summary = write_tsv_summary(
            out,
            out / "deferred" / "wfn_only_bases.tsv",
            ["word", "sources"],
            (
                f"{word}\t{format_sources(SourceFlag.POLISH_WFN)}"
                for word in wfn_bases
            ),
            sampling,
        )
        uncut = sorted_out.write_uncut(out, sampling)
        return cls(
            several=several,
            ambiguous=ambiguous,
            wfn_bases=wfn_summary,
            uncut=uncut,
        )

    def summary_tables(self) -> dict[str, dict[str, object]]:
        """Return deferred table summaries in ``SUMMARY.yaml`` order."""
        return {
            "ambiguous_cuts": self.ambiguous,
            "several_cuts": self.several,
            "no_cut": self.uncut,
            "wfn_only_bases": self.wfn_bases,
        }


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
