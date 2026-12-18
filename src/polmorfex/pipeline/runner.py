"""End-to-end execution of the polmorfex morphological pipeline."""

import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import (
    BASE_LEMMAS_DIRNAME,
    COMPOUNDS_DIRNAME,
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_STAGES_DIR,
    DERIVATIONAL_SEG_DIRNAME,
    INFLECTIONAL_SEG_DIRNAME,
    MORPH_INVENTORY_DIRNAME,
    PARSED_SOURCES_DIRNAME,
    WORD_RELATIONS_DIRNAME,
    WORDS_DIRNAME,
)
from polmorfex.pipeline.base_lemmas import (
    BaseLemmasOptions,
    BaseLemmasResult,
    collect_base_lemmas,
)
from polmorfex.pipeline.compound_detection import (
    CompoundDetectionOptions,
    CompoundDetectionResult,
    detect_compounds,
)
from polmorfex.pipeline.derivational_segmentation import (
    DerivationalSegmentationOptions,
    DerivationalSegmentationResult,
    segment_derivations,
)
from polmorfex.pipeline.inflectional_segmentation import (
    InflectionalSegmentationOptions,
    InflectionalSegmentationResult,
    segment_inflections,
)
from polmorfex.pipeline.morph_inventory import (
    MorphInventoryOptions,
    MorphInventoryResult,
    build_morph_inventory,
)
from polmorfex.pipeline.parsed_sources import (
    ParsedSourcesOptions,
    ParsedSourcesResult,
    parse_sources,
)
from polmorfex.pipeline.word_relations import (
    WordRelationsOptions,
    WordRelationsResult,
    build_word_relations,
)
from polmorfex.pipeline.words import (
    WordsOptions,
    WordsResult,
    collect_words,
)

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class PipelineOptions:
    """Top-level paths and concurrency for a full pipeline run."""

    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    stages_dir: Path = DEFAULT_STAGES_DIR
    workers: int | None = None


@dataclass(frozen=True, slots=True)
class PipelineResult:
    """Results collected from every step of a full pipeline run."""

    parsed_sources: ParsedSourcesResult
    words: WordsResult
    word_relations: WordRelationsResult
    base_lemmas: BaseLemmasResult
    derivations: DerivationalSegmentationResult
    compounds: CompoundDetectionResult
    inflections: InflectionalSegmentationResult
    morph_inventory: MorphInventoryResult
    elapsed_seconds: float


def run_pipeline(options: PipelineOptions | None = None) -> PipelineResult:
    """Run all pipeline steps in dependency order."""
    t0 = time.perf_counter()
    opts = options if options is not None else PipelineOptions()
    stages = opts.stages_dir

    parsed_dir = stages / PARSED_SOURCES_DIRNAME
    words_dir = stages / WORDS_DIRNAME
    base_dir = stages / BASE_LEMMAS_DIRNAME
    relations_dir = stages / WORD_RELATIONS_DIRNAME
    deriv_seg_dir = stages / DERIVATIONAL_SEG_DIRNAME
    compounds_dir = stages / COMPOUNDS_DIRNAME
    infl_seg_dir = stages / INFLECTIONAL_SEG_DIRNAME
    inventory_dir = stages / MORPH_INVENTORY_DIRNAME

    parsed_res = parse_sources(
        ParsedSourcesOptions(
            sources_dir=opts.sources_dir,
            downloads_dir=opts.downloads_dir,
            output_dir=parsed_dir,
            workers=opts.workers,
        )
    )
    words_res = collect_words(
        WordsOptions(
            sources_dir=opts.sources_dir,
            downloads_dir=opts.downloads_dir,
            output_dir=words_dir,
            workers=opts.workers,
            parsed_sources_dir=parsed_dir,
        )
    )
    relations_res = build_word_relations(
        WordRelationsOptions(
            words_dir=words_dir,
            sources_dir=opts.sources_dir,
            downloads_dir=opts.downloads_dir,
            output_dir=relations_dir,
            workers=opts.workers,
            parsed_sources_dir=parsed_dir,
        )
    )
    base_res = collect_base_lemmas(
        BaseLemmasOptions(
            words_dir=words_dir,
            sources_dir=opts.sources_dir,
            output_dir=base_dir,
        )
    )
    deriv_res = segment_derivations(
        DerivationalSegmentationOptions(
            sources_dir=opts.sources_dir,
            word_relations_dir=relations_dir,
            output_dir=deriv_seg_dir,
        )
    )
    compounds_res = detect_compounds(
        CompoundDetectionOptions(
            sources_dir=opts.sources_dir,
            derivations_seg_dir=deriv_seg_dir,
            word_relations_dir=relations_dir,
            output_dir=compounds_dir,
        )
    )
    infl_res = segment_inflections(
        InflectionalSegmentationOptions(
            sources_dir=opts.sources_dir,
            word_relations_dir=relations_dir,
            derivations_seg_dir=deriv_seg_dir,
            compounds_dir=compounds_dir,
            output_dir=infl_seg_dir,
        )
    )
    inventory_res = build_morph_inventory(
        MorphInventoryOptions(
            sources_dir=opts.sources_dir,
            base_lemmas_dir=base_dir,
            word_relations_dir=relations_dir,
            derivations_seg_dir=deriv_seg_dir,
            compounds_dir=compounds_dir,
            inflections_seg_dir=infl_seg_dir,
            output_dir=inventory_dir,
        )
    )
    return PipelineResult(
        parsed_sources=parsed_res,
        words=words_res,
        word_relations=relations_res,
        base_lemmas=base_res,
        derivations=deriv_res,
        compounds=compounds_res,
        inflections=infl_res,
        morph_inventory=inventory_res,
        elapsed_seconds=round(time.perf_counter() - t0, 2),
    )
