"""Functions of the ``derivational_segmentation`` stage."""

import time
from collections import Counter, defaultdict
from contextlib import ExitStack
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    SampledTsvWriter,
    TsvSampling,
    atomic_stage,
    prepare_output_dir,
    read_columns,
    sample_path_of,
    write_count_table,
    write_summary_yaml,
    write_tsv_summary,
)
from polmorfex.core.morphology import (
    INTERFIXES,
    MORPH_SEPARATOR,
    SplitReason,
    render_cuts,
    split_prefix,
    split_suffix,
)
from polmorfex.core.paths import (
    AMBIGUOUS_FILENAME,
    DERIVATIONAL_SEG_DIRNAME,
    DERIVATIONS_FILENAME,
    NO_CUT_FILENAME,
)
from polmorfex.core.sampling import in_canary_sample, in_pair_sample
from polmorfex.core.source_flags import (
    SourceFlag,
    format_sources,
    mask_from_csv,
    public_source_mask,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.core.morphology import Split
from polmorfex.pipeline.derivational_segmentation.constants import (
    AMBIGUOUS_CUT_COLUMNS,
    COLUMNS,
    DEFERRED_COLUMNS,
    MORPH_LISTS,
    TABLE_FILENAMES,
)
from polmorfex.pipeline.derivational_segmentation.dataclasses import (
    CutSets,
    DeferredSummaries,
    DerivationalSegmentationOptions,
    DerivationalSegmentationResult,
    Pair,
    SegmentationContext,
    SegmentationCounts,
    SortContext,
    SortedOutputs,
)


def affixed_pairs(
    path: Path, relation: str, sources_column: str
) -> Iterator[Pair]:
    """Yield the affixed word pairs of one relation table."""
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
        yield Pair(
            word,
            base,
            relation,
            morpheme,
            affix_type,
            split,
            mask_from_csv(sources),
        )


def classify_direct_word(
    word: str,
    prefs: set[int],
    suffs: set[int],
    sources: int,
    sctx: SortContext,
) -> None:
    """Sort a word with direct cuts into its output lists."""
    out = sctx.out
    source_text = format_sources(sources)
    if len(prefs) > 1:
        morphs = render_cuts(word, prefs | suffs)
        out.ambiguous.append(
            f"{word}\t{morphs}\tmultiple_prefix_cuts\t{source_text}"
        )
        out.ambiguous_reasons["multiple_prefix_cuts"] += 1
        return
    if len(suffs) > 1:
        morphs = render_cuts(word, prefs | suffs)
        out.several.append(f"{word}\t{morphs}\t{source_text}")
        return
    if len(prefs) == 1 and not suffs:
        morphs = render_cuts(word, prefs)
        sctx.tables["prefix"].write(
            (word, morphs, source_text),
            sampled=in_canary_sample(word, sctx.sample_modulus),
        )
        head, tail = morphs.split(MORPH_SEPARATOR)
        sctx.record_morph("prefixes", head, sources)
        sctx.record_morph("stems", tail, sources)
        return
    if len(suffs) == 1 and not prefs:
        morphs = render_cuts(word, suffs)
        sctx.tables["suffix"].write(
            (word, morphs, source_text),
            sampled=in_canary_sample(word, sctx.sample_modulus),
        )
        head, tail = morphs.split(MORPH_SEPARATOR)
        sctx.record_morph("stems", head, sources)
        sctx.record_morph("suffixes", tail, sources)
        return
    p_cut = next(iter(prefs))
    s_cut = next(iter(suffs))
    if p_cut >= s_cut:
        morphs = render_cuts(word, prefs | suffs)
        out.ambiguous.append(
            f"{word}\t{morphs}\toverlapping_affixes\t{source_text}"
        )
        out.ambiguous_reasons["overlapping_affixes"] += 1
        return
    morphs = render_cuts(word, {p_cut, s_cut})
    sctx.tables["prefix_suffix"].write(
        (word, morphs, source_text),
        sampled=in_canary_sample(word, sctx.sample_modulus),
    )
    pref_part, stem_part, suff_part = morphs.split(MORPH_SEPARATOR)
    sctx.record_morph("prefixes", pref_part, sources)
    sctx.record_morph("stems", stem_part, sources)
    sctx.record_morph("suffixes", suff_part, sources)


def write_deferred_tables(
    out: Path,
    public_sources: int,
    sample_modulus: int,
    sorted_out: SortedOutputs,
    wfn_bases: list[str],
) -> DeferredSummaries:
    """Write deferred output tables and return their summaries."""
    several_summary = write_tsv_summary(
        out,
        out / "deferred" / "several_cuts.tsv",
        COLUMNS,
        sorted_out.several,
        TsvSampling(public_sources, sample_modulus),
    )
    ambiguous_summary = write_tsv_summary(
        out,
        out / "linguistic" / "ambiguous_cuts.tsv",
        AMBIGUOUS_CUT_COLUMNS,
        sorted_out.ambiguous,
        TsvSampling(public_sources, sample_modulus),
    )
    wfn_bases_summary = write_tsv_summary(
        out,
        out / "deferred" / "wfn_only_bases.tsv",
        ["word", "sources"],
        (
            f"{word}\t{format_sources(SourceFlag.POLISH_WFN)}"
            for word in wfn_bases
        ),
        TsvSampling(public_sources, sample_modulus),
    )
    uncut_summary = write_tsv_summary(
        out,
        out / NO_CUT_FILENAME,
        ["word", "sources"],
        sorted_out.uncut,
        TsvSampling(public_sources, sample_modulus),
    )
    return DeferredSummaries(
        several=several_summary,
        ambiguous=ambiguous_summary,
        wfn_bases=wfn_bases_summary,
        uncut=uncut_summary,
    )


def write_morph_tables(
    out: Path,
    public_sources: int,
    sample_modulus: int,
    morph_counts: dict[str, Counter[str]],
    morph_sources: dict[str, dict[str, int]],
) -> dict[str, dict[str, object]]:
    """Write morph count tables and return their summaries."""
    return {
        name: write_count_table(
            out,
            out / f"{name}.tsv",
            counts,
            morph_sources[name],
            TsvSampling(public_sources, sample_modulus),
        )
        for name, counts in morph_counts.items()
    }


def write_interfix_table(
    out: Path, public_sources: int, sample_modulus: int
) -> dict[str, object]:
    """Write the interfixes table and return its summary."""
    return write_tsv_summary(
        out,
        out / "interfixes.tsv",
        ["interfix"],
        INTERFIXES,
        TsvSampling(public_sources, sample_modulus, constants=True),
    )


def open_segmentation_tables(
    stack: ExitStack, out: Path, public_sources: int
) -> tuple[dict[str, SampledTsvWriter], SampledTsvWriter]:
    """Open the active table writers and the alternations writer."""
    tables = {
        affix_type: SampledTsvWriter(
            stack,
            (out / filename, sample_path_of(out / filename)),
            COLUMNS,
            public_sources=public_sources,
        )
        for affix_type, filename in TABLE_FILENAMES.items()
    }
    alternations = SampledTsvWriter(
        stack,
        (
            out / "linguistic" / "alternations.tsv",
            out / "linguistic" / "sample_alternations.tsv",
        ),
        DEFERRED_COLUMNS,
        public_sources=public_sources,
    )
    return tables, alternations


def sort_words(
    cut_sets: CutSets,
    tables: dict[str, SampledTsvWriter],
    morph_counts: dict[str, Counter[str]],
    morph_sources: dict[str, dict[str, int]],
    sample_modulus: int,
) -> SortedOutputs:
    """Route every word to active, deferred, or linguistic outputs."""
    out = SortedOutputs(
        several=[],
        uncut=[],
        ambiguous=[],
        ambiguous_reasons=Counter(),
    )
    sctx = SortContext(
        tables, morph_counts, morph_sources, sample_modulus, out
    )
    for word in sorted(cut_sets.all_words):
        prefs = cut_sets.direct_prefix.get(word, set())
        suffs = cut_sets.direct_suffix.get(word, set())
        if prefs or suffs:
            classify_direct_word(
                word, prefs, suffs, cut_sets.direct_sources[word], sctx
            )
            continue
        bases = cut_sets.base_end.get(word, set())
        sources = cut_sets.base_sources[word]
        if not bases:
            out.uncut.append(
                f"{word}\t{format_sources(cut_sets.word_sources[word])}"
            )
        elif len(bases) == 1:
            morphs = render_cuts(word, bases)
            tables["suffix"].write(
                (word, morphs, format_sources(sources)),
                sampled=in_canary_sample(word, sample_modulus),
            )
            head, tail = morphs.split(MORPH_SEPARATOR)
            sctx.record_morph("stems", head, sources)
            sctx.record_morph("suffixes", tail, sources)
        else:
            morphs = render_cuts(word, bases)
            out.ambiguous.append(
                f"{word}\t{morphs}\tmultiple_base_cuts\t{format_sources(sources)}"
            )
            out.ambiguous_reasons["multiple_base_cuts"] += 1
    return out


def record_cuts(pair: Pair, split: Split, cut_sets: CutSets) -> None:
    """Record the cuts of ``pair`` in ``cut_sets``."""
    word_cut, base_cut = split
    cut_sets.all_words.add(pair.word)
    cut_sets.word_sources[pair.word] |= pair.sources
    if pair.sources != SourceFlag.POLISH_WFN:
        cut_sets.all_words.add(pair.base)
        cut_sets.word_sources[pair.base] |= pair.sources
    else:
        cut_sets.wfn_bases.add(pair.base)
    if 0 < word_cut < len(pair.word):
        cut_sets.direct_sources[pair.word] |= pair.sources
        if pair.affix_type == "prefix":
            cut_sets.direct_prefix[pair.word].add(word_cut)
        else:
            cut_sets.direct_suffix[pair.word].add(word_cut)
    if 0 < base_cut < len(pair.base):
        cut_sets.base_end[pair.base].add(base_cut)
        cut_sets.base_sources[pair.base] |= pair.sources


def collect_cuts(
    opts: DerivationalSegmentationOptions,
    alternations: SampledTsvWriter,
) -> tuple[CutSets, Counter[str], Counter[str]]:
    """Collect cuts for pairs; unsplittable pairs go to alternations."""
    segmented: Counter[str] = Counter()
    linguistic: Counter[str] = Counter()
    cut_sets = CutSets(
        all_words=set(),
        direct_prefix=defaultdict(set),
        direct_suffix=defaultdict(set),
        base_end=defaultdict(set),
        wfn_bases=set(),
        word_sources=defaultdict(int),
        direct_sources=defaultdict(int),
        base_sources=defaultdict(int),
    )
    sources = (
        affixed_pairs(
            opts.word_relations_dir / DERIVATIONS_FILENAME,
            "derivation",
            "sources",
        ),
        affixed_pairs(
            opts.word_relations_dir / AMBIGUOUS_FILENAME,
            "ambiguous",
            "derivation_sources",
        ),
    )
    for pairs in sources:
        for pair in pairs:
            split = pair.split
            if MORPH_SEPARATOR in pair.word or MORPH_SEPARATOR in pair.base:
                split = SplitReason.PLUS_IN_WORD
            if isinstance(split, SplitReason):
                linguistic[split.value] += 1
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
                    sampled=in_pair_sample(
                        pair.word,
                        pair.base,
                        opts.alternation_sample_modulus,
                    ),
                )
                continue
            segmented[pair.relation] += 1
            record_cuts(pair, split, cut_sets)
    return cut_sets, segmented, linguistic


def segmentation_summary(ctx: SegmentationContext) -> dict[str, object]:
    """Build the ``SUMMARY.yaml`` mapping for the stage."""
    counts = ctx.counts
    tables = ctx.tables
    return {
        "stage": DERIVATIONAL_SEG_DIRNAME,
        "description": (
            "One row per word of the derivational and ambiguous Stage 02 "
            "pairs, prioritizing direct word affixes over reverse base-end "
            "cuts. Words with a single prefix, a single suffix, or one "
            "non-overlapping prefix+suffix pair go to active tables; words "
            "with multiple direct suffix cuts go to deferred/; alternations "
            "and ambiguous cuts (multiple base-end or prefix cuts) live "
            "under linguistic/."
        ),
        "words": {
            affix_type: table.rows for affix_type, table in tables.items()
        },
        "pairs_used": dict(counts.segmented),
        "linguistic": {
            "alternations": dict(counts.linguistic),
            "ambiguous_cuts": dict(counts.ambiguous_cuts),
        },
        "words_with_several_cuts": counts.words_with_several_cuts,
        "words_with_no_cut": counts.words_with_no_cut,
        "wfn_only_bases": len(ctx.wfn_bases),
        "tables": {
            "prefix_segmentations": tables["prefix"].summary(ctx.out),
            "suffix_segmentations": tables["suffix"].summary(ctx.out),
            "prefix_suffix_segmentations": tables["prefix_suffix"].summary(
                ctx.out
            ),
            "alternations": ctx.alternations.summary(ctx.out),
            "ambiguous_cuts": ctx.deferred.ambiguous,
            "several_cuts": ctx.deferred.several,
            "no_cut": ctx.deferred.uncut,
            "wfn_only_bases": ctx.deferred.wfn_bases,
            **ctx.morph_summaries,
            "interfixes": ctx.interfixes_summary,
        },
    }


def segmentation_result(
    ctx: SegmentationContext, elapsed_seconds: float
) -> DerivationalSegmentationResult:
    """Build the stage result from the shared run context."""
    counts = ctx.counts
    tables = ctx.tables
    return DerivationalSegmentationResult(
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
        morphs={name: len(freqs) for name, freqs in ctx.morph_counts.items()},
        elapsed_seconds=elapsed_seconds,
    )


@atomic_stage(DerivationalSegmentationOptions)
def segment_derivations(
    options: DerivationalSegmentationOptions | None = None,
) -> DerivationalSegmentationResult:
    """Split derivational and ambiguous pairs into morphs."""
    t0 = time.perf_counter()
    opts = (
        options if options is not None else DerivationalSegmentationOptions()
    )
    out = opts.output_dir
    summary_path = prepare_output_dir(out)
    public_sources = public_source_mask(opts.sources_dir)

    with ExitStack() as stack:
        tables, alternations = open_segmentation_tables(
            stack, out, public_sources
        )
        cut_sets, segmented, linguistic = collect_cuts(opts, alternations)
        morph_counts: dict[str, Counter[str]] = {
            name: Counter() for name in MORPH_LISTS
        }
        morph_sources: dict[str, dict[str, int]] = {
            name: {} for name in MORPH_LISTS
        }
        sorted_out = sort_words(
            cut_sets, tables, morph_counts, morph_sources, opts.sample_modulus
        )

    # Write deferred and uncut tables
    wfn_bases = sorted(cut_sets.wfn_bases - cut_sets.all_words)
    deferred = write_deferred_tables(
        out, public_sources, opts.sample_modulus, sorted_out, wfn_bases
    )

    # Write morph count tables
    morph_summaries = write_morph_tables(
        out, public_sources, opts.sample_modulus, morph_counts, morph_sources
    )

    # Write interfix table
    interfixes_summary = write_interfix_table(
        out, public_sources, opts.sample_modulus
    )

    counts = SegmentationCounts(
        segmented=dict(segmented),
        linguistic=dict(sorted(linguistic.items())),
        ambiguous_cuts=dict(sorted(sorted_out.ambiguous_reasons.items())),
        words_with_several_cuts=len(sorted_out.several),
        words_with_no_cut=len(sorted_out.uncut),
    )
    ctx = SegmentationContext(
        out=out,
        summary_path=summary_path,
        tables=tables,
        alternations=alternations,
        wfn_bases=wfn_bases,
        deferred=deferred,
        morph_counts=morph_counts,
        morph_summaries=morph_summaries,
        interfixes_summary=interfixes_summary,
        counts=counts,
    )
    write_summary_yaml(summary_path, segmentation_summary(ctx))
    return segmentation_result(ctx, round(time.perf_counter() - t0, 2))
