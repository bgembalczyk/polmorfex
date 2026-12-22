"""Functions of the ``morph_inventory`` stage."""

import heapq
import time
from contextlib import ExitStack
from typing import TYPE_CHECKING

from polmorfex.core.io import (
    SampledTsvWriter,
    atomic_stage,
    manifest_sha256,
    prepare_output_dir,
    require_order,
    sample_path_of,
    write_summary_yaml,
)
from polmorfex.core.morphology import MORPH_SEPARATOR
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
    TYPED_SEGMENTS_FILENAME,
    UNINFLECTED_WORDS_FILENAME,
    WORD_MORPHS_FILENAME,
    WORD_RELATIONS_DIRNAME,
)
from polmorfex.core.sampling import in_canary_sample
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
    WordRecord,
)
from polmorfex.pipeline.typed_segments import iter_typed_segments

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path

    from polmorfex.pipeline.types import (
        Heuristic,
    )
from polmorfex.pipeline.morph_inventory.constants import (
    WORD_MORPHS_COLUMNS,
)
from polmorfex.pipeline.morph_inventory.dataclasses import (
    MorphInventoryOptions,
    MorphInventoryResult,
    UpstreamContext,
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


def merge_word_streams(
    streams: Iterable[Iterator[WordRecord]],
) -> Iterator[WordRecord]:
    """Merge sorted ``WordRecord`` streams and validate their order."""
    return require_order(
        heapq.merge(
            *streams,
            key=lambda rec: (rec.word, rec.base_lemma, rec.analysis_source),
        ),
        lambda rec: (rec.word, rec.base_lemma, rec.analysis_source),
        "merged word records",
    )


def iter_typed_segment_records(
    typed_path: Path,
    ctx: UpstreamContext,
) -> Iterator[WordRecord]:
    """Yield ``WordRecord`` items directly from Stage 03d Parquet."""
    for row in iter_typed_segments(typed_path):
        source = row.analysis_source
        if source == "03d_uninflected":
            mask = row.source_mask | ctx.base_lemma_masks.get(row.word, 0)
            yield WordRecord(
                word=row.word,
                base_lemma=row.base_lemma,
                pieces=row.segments,
                analysis_source=source,
                is_citation=True,
                pos=row.pos,
                source_mask=mask,
                nkjp1m_freq=row.nkjp1m_freq,
                tags=row.tags,
            )
            continue
        if source in {"03d_adverb", "03d_adverb_propagated"}:
            mask = row.source_mask | ctx.base_lemma_masks.get(row.word, 0)
            adv_facts = (
                *((row.source_mask,) if row.source_mask else ()),
                *(
                    (ctx.cut_masks.get(row.base_lemma, 0),)
                    if row.base_lemma in ctx.lemma_spans
                    else ()
                ),
            )
            yield WordRecord(
                word=row.word,
                base_lemma=row.base_lemma,
                pieces=row.segments,
                analysis_source=source,
                is_citation=False,
                pos=row.pos,
                source_mask=mask,
                nkjp1m_freq=row.nkjp1m_freq,
                tags=row.tags,
                has_infl_prefix=row.has_infl_prefix,
                facts=adv_facts,
            )
            continue
        if not row.proper and row.base_lemma not in ctx.base_lemma_masks:
            ctx.audit.note("lemma_not_in_base_lemmas", row.base_lemma)
        if row.is_citation and row.word not in ctx.identity_meta:
            ctx.audit.note("missing_identity_form", row.word)
        facts: list[int] = [row.source_mask] if row.source_mask else []
        if not row.proper and row.base_lemma in ctx.lemma_spans:
            facts.append(ctx.cut_masks.get(row.base_lemma, 0))
        mask = (
            row.source_mask | ctx.deriv_sources.get(row.word, 0)
            if row.is_citation and not row.proper
            else row.source_mask
        )
        pos = (
            row.pos
            if row.pos or row.proper
            else ctx.word_target_pos.get(row.base_lemma, "")
        )
        yield WordRecord(
            word=row.word,
            base_lemma=row.base_lemma,
            pieces=row.segments,
            analysis_source=source,
            is_citation=row.is_citation,
            pos=pos,
            source_mask=mask,
            nkjp1m_freq=row.nkjp1m_freq,
            tags=row.tags,
            zero_ending=row.zero_ending,
            has_infl_prefix=row.has_infl_prefix,
            facts=tuple(facts),
        )


def iter_with_deriv_fallback(
    primary: Iterator[WordRecord],
    deriv_compound_words: set[str],
    ctx: UpstreamContext,
) -> Iterator[WordRecord]:
    """Merge ``primary`` with unseen deriv/compound words once."""
    if not deriv_compound_words:
        yield from primary
        return
    sorted_deriv = sorted(deriv_compound_words)
    seen: set[str] = set()
    idx = 0
    total = len(sorted_deriv)
    for rec in primary:
        while idx < total and sorted_deriv[idx] < rec.word:
            word = sorted_deriv[idx]
            idx += 1
            if word not in seen:
                yield from ctx.iter_deriv_and_compound_only([word])
        if rec.word in deriv_compound_words:
            seen.add(rec.word)
        yield rec
    while idx < total:
        word = sorted_deriv[idx]
        idx += 1
        if word not in seen:
            yield from ctx.iter_deriv_and_compound_only([word])


def iter_merged_word_records(
    opts: MorphInventoryOptions,
    ctx: UpstreamContext,
    deriv_compound_only: list[str],
) -> Iterator[WordRecord]:
    """Yield all Stage 04 ``WordRecord`` items in canonical order."""
    typed_path = opts.inflections_seg_dir / TYPED_SEGMENTS_FILENAME
    if typed_path.is_file():
        primary = require_order(
            iter_typed_segment_records(typed_path, ctx),
            lambda rec: (rec.word, rec.base_lemma, rec.analysis_source),
            TYPED_SEGMENTS_FILENAME,
        )
        return iter_with_deriv_fallback(primary, set(deriv_compound_only), ctx)
    streams = (
        ctx.iter_inflection_stream(
            opts.word_relations_dir, opts.inflections_seg_dir, proper=False
        ),
        ctx.iter_inflection_stream(
            opts.word_relations_dir, opts.inflections_seg_dir, proper=True
        ),
        ctx.iter_adverbs(opts.inflections_seg_dir),
        ctx.iter_uninflected(opts.inflections_seg_dir),
    )
    primary = merge_word_streams(streams)
    return iter_with_deriv_fallback(primary, set(deriv_compound_only), ctx)


def stream_word_morphs(
    opts: MorphInventoryOptions,
    ctx: UpstreamContext,
    collector: MorphCollector,
    deriv_compound_only: list[str],
    watched: Heuristic,
) -> dict[str, object]:
    """Write the word-to-morph table and feed the collector."""
    out = opts.output_dir
    merged = iter_merged_word_records(opts, ctx, deriv_compound_only)
    public = collector.public_sources

    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (
                out / WORD_MORPHS_FILENAME,
                sample_path_of(out / WORD_MORPHS_FILENAME),
            ),
            WORD_MORPHS_COLUMNS,
            public_sources=collector.public_sources,
        )
        for rec in merged:
            morphs = rec.morphs_str()
            types = rec.types_str()
            shown_mask = rec.shown_mask(public)
            collector.record(
                rec, morphs=morphs, types=types, shown_mask=shown_mask
            )
            shown = shown_mask != 0
            if morphs.replace(MORPH_SEPARATOR, "") != rec.word:
                ctx.audit.note(
                    "surface_differs_from_word",
                    f"{rec.word}={morphs}",
                )
            if rec.word in watched:
                watched[rec.word].append((morphs, rec.analysis_source, shown))
            sampled = in_canary_sample(rec.word, opts.word_sample_modulus)
            row = rec.as_tsv_tuple(morphs=morphs, types=types)
            if shown:
                writer.write(row, sampled=sampled)
            else:
                # A fact of a closed source stays out of the sample.
                writer.write_public(row, None, sampled=sampled)
    return writer.summary(out)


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
