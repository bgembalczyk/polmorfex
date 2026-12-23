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
from polmorfex.core.source_flags import (
    public_source_mask,
)

if TYPE_CHECKING:
    from collections import Counter
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.core.types import Split
from polmorfex.pipeline.derivational_segmentation.constants import (
    COLUMNS,
    DEFERRED_COLUMNS,
    TABLE_FILENAMES,
)
from polmorfex.pipeline.derivational_segmentation.cut_sets import CutSets
from polmorfex.pipeline.derivational_segmentation.dataclasses import (
    DerivationalSegmentationOptions,
)
from polmorfex.pipeline.derivational_segmentation.deferred_summaries import (
    DeferredSummaries,
)
from polmorfex.pipeline.derivational_segmentation.pair import Pair
from polmorfex.pipeline.derivational_segmentation.segmentation_context import (
    SegmentationContext,
)
from polmorfex.pipeline.derivational_segmentation.segmentation_counts import (
    SegmentationCounts,
)
from polmorfex.pipeline.derivational_segmentation.sort_context import (
    SortContext,
)
from polmorfex.pipeline.derivational_segmentation.sorted_outputs import (
    SortedOutputs,
)

from .derivational_segmentation_result import (
    DerivationalSegmentationResult,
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
    return DeferredSummaries.write(
        out, TsvSampling(public_sources, sample_modulus), sorted_out, wfn_bases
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
    return ctx.summary()


def segmentation_result(
    ctx: SegmentationContext, elapsed_seconds: float
) -> DerivationalSegmentationResult:
    """Build the stage result from the shared run context."""
    return DerivationalSegmentationResult.from_run(ctx, elapsed_seconds)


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
    deferred = DeferredSummaries.write(
        out,
        TsvSampling(public_sources, opts.sample_modulus),
        sorted_out,
        wfn_bases,
    )

    # Write morph count tables
    morph_summaries = sctx.write_morph_tables(out, public_sources)

    # Write interfix table
    interfixes_summary = write_interfix_table(
        out, public_sources, opts.sample_modulus
    )

    counts = SegmentationCounts.from_outputs(cut_sets, sorted_out)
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
    write_summary_yaml(summary_path, ctx.summary())
    return DerivationalSegmentationResult.from_run(
        ctx, round(time.perf_counter() - t0, 2)
    )
