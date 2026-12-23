"""Functions of the ``morph_inventory`` stage."""

import time
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    atomic_stage,
    prepare_output_dir,
    write_summary_yaml,
)
from polmorfex.core.paths import MORPH_INVENTORY_DIRNAME
from polmorfex.core.source_flags import (
    public_source_mask,
)
from polmorfex.pipeline.manual_segmentations import (
    read_annotations,
    write_manual_segmentations,
)
from polmorfex.pipeline.morph_stats import (
    MorphCollector,
)

if TYPE_CHECKING:
    from polmorfex.pipeline.types import (
        Heuristic,
    )
from polmorfex.pipeline.morph_inventory.dataclasses import (
    MorphInventoryOptions,
)
from polmorfex.pipeline.morph_inventory.digests import (
    upstream_digests,
)
from polmorfex.pipeline.morph_inventory.morph_inventory_result import (
    MorphInventoryResult,
)
from polmorfex.pipeline.morph_inventory.streaming import (
    stream_word_morphs,
)
from polmorfex.pipeline.morph_inventory.upstream_context import UpstreamContext


@atomic_stage(MorphInventoryOptions)
def build_morph_inventory(
    options: MorphInventoryOptions | None = None,
) -> MorphInventoryResult:
    """Build unified word decompositions and morph inventories."""
    t0 = time.perf_counter()
    opts = options if options is not None else MorphInventoryOptions()
    out = opts.output_dir
    summary_path = prepare_output_dir(out)

    ctx = UpstreamContext.load(opts)
    deriv_compound_only = sorted(ctx.deriv_compound_words())

    public_sources = public_source_mask(opts.sources_dir)
    collector = MorphCollector(
        set(ctx.base_lemma_masks), ctx.deriv_pos, public_sources
    )
    annotations = (
        []
        if opts.parsed_sources_dir is None
        else read_annotations(opts.parsed_sources_dir)
    )
    watched: Heuristic = {item.word.lower(): [] for item in annotations}
    word_morphs_summary = stream_word_morphs(
        opts, ctx, collector, deriv_compound_only, watched
    )
    tables_extra: dict[str, object] = {}
    manual: dict[str, object] = {"requested": False}
    if opts.parsed_sources_dir is not None:
        tables_extra["manual_segmentations"], manual = (
            write_manual_segmentations(
                out, annotations, watched, public_sources
            )
        )
    written = collector.write_morph_tables(out, opts.stem_sample_modulus)

    summary = {
        "stage": MORPH_INVENTORY_DIRNAME,
        "description": (
            "Unified typed word-to-morph decompositions across all active "
            "Stages 03b, 03c, and 03d outputs (including proper names, "
            "agglutinative verb clitics, NKJP1M frequencies, and full "
            "grammatical tags), plus rich per-morph-type inventories."
        ),
        "upstream_inputs": upstream_digests(opts),
        "pipeline_coverage": collector.coverage_summary(),
        "manual_segmentations": manual,
        "integrity": ctx.audit.summary(),
        "morph_inventory": written.inventory,
        "tables": {
            "word_morphs": word_morphs_summary,
            **tables_extra,
            **written.tables,
        },
    }
    write_summary_yaml(summary_path, summary)

    return MorphInventoryResult.from_run(
        out,
        summary_path,
        collector,
        written,
        round(time.perf_counter() - t0, 2),
    )
