"""Bind every stage function to the shared run options."""

from functools import partial
from typing import TYPE_CHECKING

from polmorfex.core.paths import (
    BASE_LEMMAS_DIRNAME,
    COMPOUNDS_DIRNAME,
    DERIVATIONAL_SEG_DIRNAME,
    INFLECTIONAL_SEG_DIRNAME,
    MORPH_INVENTORY_DIRNAME,
    PARSED_SOURCES_DIRNAME,
    RAW_SOURCES_DIRNAME,
    SOURCE_WORDS_DIRNAME,
    WORD_RELATIONS_DIRNAME,
    WORDS_DIRNAME,
)
from polmorfex.pipeline.base_lemmas import (
    BaseLemmasOptions,
    collect_base_lemmas,
)
from polmorfex.pipeline.compound_detection import (
    CompoundDetectionOptions,
    detect_compounds,
)
from polmorfex.pipeline.derivational_segmentation import (
    DerivationalSegmentationOptions,
    segment_derivations,
)
from polmorfex.pipeline.inflectional_segmentation import (
    InflectionalSegmentationOptions,
    segment_inflections,
)
from polmorfex.pipeline.morph_inventory import (
    MorphInventoryOptions,
    build_morph_inventory,
)
from polmorfex.pipeline.parsed_sources import (
    ParsedSourcesOptions,
    parse_sources,
)
from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    export_raw_sources,
)
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.word_relations import (
    WordRelationsOptions,
    build_word_relations,
)
from polmorfex.pipeline.words import (
    WordsOptions,
    collect_words,
)

if TYPE_CHECKING:
    from polmorfex.pipeline.runner.dataclasses import PipelineOptions
    from polmorfex.pipeline.runner.protocols import StageTask


def stage_tasks(
    opts: PipelineOptions,
) -> tuple[StageTask, ...]:
    """Bind individual stage functions to the shared paths."""
    stages = opts.stages_dir

    parsed_dir = stages / PARSED_SOURCES_DIRNAME
    words_dir = stages / WORDS_DIRNAME
    base_dir = stages / BASE_LEMMAS_DIRNAME
    relations_dir = stages / WORD_RELATIONS_DIRNAME
    deriv_seg_dir = stages / DERIVATIONAL_SEG_DIRNAME
    compounds_dir = stages / COMPOUNDS_DIRNAME
    infl_seg_dir = stages / INFLECTIONAL_SEG_DIRNAME
    inventory_dir = stages / MORPH_INVENTORY_DIRNAME

    return (
        partial(
            export_raw_sources,
            RawSourcesOptions(
                sources_dir=opts.sources_dir,
                downloads_dir=opts.downloads_dir,
                output_dir=stages / RAW_SOURCES_DIRNAME,
                workers=opts.workers,
                source_ids=opts.source_ids,
            ),
        ),
        partial(
            export_source_words,
            SourceWordsOptions(
                sources_dir=opts.sources_dir,
                raw_dir=stages / RAW_SOURCES_DIRNAME,
                output_dir=stages / SOURCE_WORDS_DIRNAME,
                workers=opts.workers,
            ),
        ),
        partial(
            parse_sources,
            ParsedSourcesOptions(
                sources_dir=opts.sources_dir,
                source_words_dir=stages / SOURCE_WORDS_DIRNAME,
                output_dir=parsed_dir,
                workers=opts.workers,
                source_ids=opts.source_ids,
            ),
        ),
        partial(
            collect_words,
            WordsOptions(
                sources_dir=opts.sources_dir,
                downloads_dir=opts.downloads_dir,
                output_dir=words_dir,
                workers=opts.workers,
                parsed_sources_dir=parsed_dir,
            ),
        ),
        partial(
            build_word_relations,
            WordRelationsOptions(
                words_dir=words_dir,
                sources_dir=opts.sources_dir,
                downloads_dir=opts.downloads_dir,
                output_dir=relations_dir,
                workers=opts.workers,
                parsed_sources_dir=parsed_dir,
            ),
        ),
        partial(
            collect_base_lemmas,
            BaseLemmasOptions(
                words_dir=words_dir,
                sources_dir=opts.sources_dir,
                output_dir=base_dir,
            ),
        ),
        partial(
            segment_derivations,
            DerivationalSegmentationOptions(
                sources_dir=opts.sources_dir,
                word_relations_dir=relations_dir,
                output_dir=deriv_seg_dir,
            ),
        ),
        partial(
            detect_compounds,
            CompoundDetectionOptions(
                sources_dir=opts.sources_dir,
                derivations_seg_dir=deriv_seg_dir,
                word_relations_dir=relations_dir,
                output_dir=compounds_dir,
            ),
        ),
        partial(
            segment_inflections,
            InflectionalSegmentationOptions(
                sources_dir=opts.sources_dir,
                word_relations_dir=relations_dir,
                derivations_seg_dir=deriv_seg_dir,
                compounds_dir=compounds_dir,
                output_dir=infl_seg_dir,
            ),
        ),
        partial(
            build_morph_inventory,
            MorphInventoryOptions(
                sources_dir=opts.sources_dir,
                base_lemmas_dir=base_dir,
                word_relations_dir=relations_dir,
                derivations_seg_dir=deriv_seg_dir,
                compounds_dir=compounds_dir,
                inflections_seg_dir=infl_seg_dir,
                source_words_dir=stages / SOURCE_WORDS_DIRNAME,
                output_dir=inventory_dir,
            ),
        ),
    )
