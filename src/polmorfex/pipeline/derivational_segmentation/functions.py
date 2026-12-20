"""Functions of the ``derivational_segmentation`` stage."""

import time
from contextlib import ExitStack
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    SampledTsvWriter,
    TsvSampling,
    atomic_stage,
    prepare_output_dir,
    sample_path_of,
    write_summary_yaml,
    write_tsv_summary,
)
from polmorfex.core.morphology import (
    INTERFIXES,
)
from polmorfex.core.paths import (
    DERIVATIONAL_SEG_DIRNAME,
)
from polmorfex.core.source_flags import (
    SourceFlag,
    format_sources,
    public_source_mask,
)

if TYPE_CHECKING:
    from collections import Counter
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.core.morphology import Split
from polmorfex.pipeline.derivational_segmentation.constants import (
    COLUMNS,
    DEFERRED_COLUMNS,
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
    return Pair.from_table(path, relation, sources_column)


def classify_direct_word(
    word: str,
    prefs: set[int],
    suffs: set[int],
    sources: int,
    sctx: SortContext,
) -> None:
    """Sort a word with direct cuts into its output lists."""
    sctx.classify_direct_word(word, prefs, suffs, sources)


def write_deferred_tables(
    out: Path,
    public_sources: int,
    sample_modulus: int,
    sorted_out: SortedOutputs,
    wfn_bases: list[str],
) -> DeferredSummaries:
    """Write deferred output tables and return their summaries."""
    sampling = TsvSampling(public_sources, sample_modulus)
    several_summary = sorted_out.write_several(out, sampling)
    ambiguous_summary = sorted_out.write_ambiguous(out, sampling)
    wfn_bases_summary = write_tsv_summary(
        out,
        out / "deferred" / "wfn_only_bases.tsv",
        ["word", "sources"],
        (
            f"{word}\t{format_sources(SourceFlag.POLISH_WFN)}"
            for word in wfn_bases
        ),
        sampling,
    )
    uncut_summary = sorted_out.write_uncut(out, sampling)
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
    return SortContext(
        tables={},
        morph_counts=morph_counts,
        morph_sources=morph_sources,
        sample_modulus=sample_modulus,
        out=SortedOutputs(),
    ).write_morph_tables(out, public_sources)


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
    sctx = SortContext(
        tables, morph_counts, morph_sources, sample_modulus, SortedOutputs()
    )
    return sctx.sort_words(cut_sets)


def record_cuts(pair: Pair, split: Split, cut_sets: CutSets) -> None:
    """Record the cuts of ``pair`` in ``cut_sets``."""
    cut_sets.record(pair, split)


def collect_cuts(
    opts: DerivationalSegmentationOptions,
    alternations: SampledTsvWriter,
) -> tuple[CutSets, Counter[str], Counter[str]]:
    """Collect cuts for pairs; unsplittable pairs go to alternations."""
    cut_sets = CutSets.collect(opts, alternations)
    return cut_sets, cut_sets.segmented, cut_sets.linguistic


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
        cut_sets = CutSets.collect(opts, alternations)
        sctx = SortContext.create(tables, opts.sample_modulus)
        sorted_out = sctx.sort_words(cut_sets)

    # Write deferred and uncut tables
    wfn_bases = cut_sets.wfn_only_bases()
    deferred = write_deferred_tables(
        out, public_sources, opts.sample_modulus, sorted_out, wfn_bases
    )

    # Write morph count tables
    morph_summaries = sctx.write_morph_tables(out, public_sources)

    # Write interfix table
    interfixes_summary = write_interfix_table(
        out, public_sources, opts.sample_modulus
    )

    counts = SegmentationCounts(
        segmented=dict(cut_sets.segmented),
        linguistic=dict(sorted(cut_sets.linguistic.items())),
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
        morph_counts=sctx.morph_counts,
        morph_summaries=morph_summaries,
        interfixes_summary=interfixes_summary,
        counts=counts,
    )
    write_summary_yaml(summary_path, segmentation_summary(ctx))
    return segmentation_result(ctx, round(time.perf_counter() - t0, 2))
