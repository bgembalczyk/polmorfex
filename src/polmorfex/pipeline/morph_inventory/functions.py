"""Functions of the ``morph_inventory`` stage."""

import time
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    atomic_stage,
    manifest_sha256,
    prepare_output_dir,
    write_summary_yaml,
)
from polmorfex.core.paths import (
    ADVERB_SEGMENTATIONS_FILENAME,
    AMBIGUOUS_FILENAME,
    BASE_LEMMAS_DIRNAME,
    COMPOUNDS_DIRNAME,
    COMPOUNDS_O_FILENAME,
    DERIVATIONAL_SEG_DIRNAME,
    DERIVATIONS_FILENAME,
    IDENTITY_FORMS_FILENAME,
    INFLECTION_SEGMENTATIONS_FILENAME,
    INFLECTIONAL_SEG_DIRNAME,
    INFLECTIONS_FILENAME,
    LEMMAS_FILENAME,
    MORPH_INVENTORY_DIRNAME,
    NO_CUT_FILENAME,
    PARSED_SOURCES_DIRNAME,
    PREFIX_SEGMENTATIONS_FILENAME,
    PREFIX_SUFFIX_SEGMENTATIONS_FILENAME,
    PROPER_INFLECTION_SEGMENTATIONS_FILENAME,
    PROPER_NAME_INFLECTIONS_FILENAME,
    SUFFIX_SEGMENTATIONS_FILENAME,
    UNINFLECTED_WORDS_FILENAME,
    WORD_RELATIONS_DIRNAME,
)
from polmorfex.core.source_flags import (
    public_source_mask,
)
from polmorfex.pipeline.manual_segmentations import (
    boundary_tables,
    read_annotations,
    write_manual_segmentations,
)
from polmorfex.pipeline.morph_stats import (
    MorphCollector,
)

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.types import (
        Heuristic,
    )
from polmorfex.pipeline.morph_inventory.dataclasses import (
    MorphInventoryOptions,
    MorphInventoryResult,
    UpstreamContext,
)
from polmorfex.pipeline.morph_inventory.streaming import (
    stream_word_morphs,
)


def upstream_digests(
    opts: MorphInventoryOptions,
) -> dict[str, dict[str, object]]:
    """Return the digests of the upstream tables the inventory used."""
    inputs: list[tuple[str, Path]] = [
        (
            f"{BASE_LEMMAS_DIRNAME}/{LEMMAS_FILENAME}",
            opts.base_lemmas_dir / LEMMAS_FILENAME,
        ),
        (
            f"{WORD_RELATIONS_DIRNAME}/{INFLECTIONS_FILENAME}",
            opts.word_relations_dir / INFLECTIONS_FILENAME,
        ),
        (
            f"{WORD_RELATIONS_DIRNAME}/{PROPER_NAME_INFLECTIONS_FILENAME}",
            opts.word_relations_dir / PROPER_NAME_INFLECTIONS_FILENAME,
        ),
        (
            f"{WORD_RELATIONS_DIRNAME}/{IDENTITY_FORMS_FILENAME}",
            opts.word_relations_dir / IDENTITY_FORMS_FILENAME,
        ),
        (
            f"{WORD_RELATIONS_DIRNAME}/{DERIVATIONS_FILENAME}",
            opts.word_relations_dir / DERIVATIONS_FILENAME,
        ),
        (
            f"{WORD_RELATIONS_DIRNAME}/{AMBIGUOUS_FILENAME}",
            opts.word_relations_dir / AMBIGUOUS_FILENAME,
        ),
        (
            f"{DERIVATIONAL_SEG_DIRNAME}/{PREFIX_SEGMENTATIONS_FILENAME}",
            opts.derivations_seg_dir / PREFIX_SEGMENTATIONS_FILENAME,
        ),
        (
            f"{DERIVATIONAL_SEG_DIRNAME}/{SUFFIX_SEGMENTATIONS_FILENAME}",
            opts.derivations_seg_dir / SUFFIX_SEGMENTATIONS_FILENAME,
        ),
        (
            f"{DERIVATIONAL_SEG_DIRNAME}/{PREFIX_SUFFIX_SEGMENTATIONS_FILENAME}",
            opts.derivations_seg_dir / PREFIX_SUFFIX_SEGMENTATIONS_FILENAME,
        ),
        (
            f"{DERIVATIONAL_SEG_DIRNAME}/{NO_CUT_FILENAME}",
            opts.derivations_seg_dir / NO_CUT_FILENAME,
        ),
        (
            f"{COMPOUNDS_DIRNAME}/{COMPOUNDS_O_FILENAME}",
            opts.compounds_dir / COMPOUNDS_O_FILENAME,
        ),
        (
            f"{INFLECTIONAL_SEG_DIRNAME}/{INFLECTION_SEGMENTATIONS_FILENAME}",
            opts.inflections_seg_dir / INFLECTION_SEGMENTATIONS_FILENAME,
        ),
        (
            (
                f"{INFLECTIONAL_SEG_DIRNAME}/"
                f"{PROPER_INFLECTION_SEGMENTATIONS_FILENAME}"
            ),
            opts.inflections_seg_dir
            / PROPER_INFLECTION_SEGMENTATIONS_FILENAME,
        ),
        (
            f"{INFLECTIONAL_SEG_DIRNAME}/{ADVERB_SEGMENTATIONS_FILENAME}",
            opts.inflections_seg_dir / ADVERB_SEGMENTATIONS_FILENAME,
        ),
        (
            f"{INFLECTIONAL_SEG_DIRNAME}/{UNINFLECTED_WORDS_FILENAME}",
            opts.inflections_seg_dir / UNINFLECTED_WORDS_FILENAME,
        ),
    ]
    if opts.parsed_sources_dir is not None:
        inputs.extend(
            (f"{PARSED_SOURCES_DIRNAME}/{source}/{path.name}", path)
            for source, path in boundary_tables(
                opts.parsed_sources_dir
            ).items()
        )
    return {
        label: {
            "bytes": path.stat().st_size,
            "sha256": manifest_sha256(path),
        }
        for label, path in inputs
        if path.is_file()
    }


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
