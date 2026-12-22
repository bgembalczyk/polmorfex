"""Bind every stage function to the shared run options."""

from dataclasses import dataclass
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
from polmorfex.pipeline.runner.constants import STAGES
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
    from collections.abc import Callable
    from pathlib import Path

    from polmorfex.pipeline.runner.dataclasses import PipelineOptions
    from polmorfex.pipeline.runner.protocols import StageTask

    StageBuilder = Callable[[PipelineOptions, "StagePaths"], StageTask]


@dataclass(frozen=True, slots=True)
class StagePaths:
    """Output directories of every stage under the run's stages dir."""

    raw_sources_dir: Path
    source_words_dir: Path
    parsed_sources_dir: Path
    words_dir: Path
    base_lemmas_dir: Path
    relations_dir: Path
    derivations_dir: Path
    compounds_dir: Path
    infl_seg_dir: Path
    inventory_dir: Path


def _stage_paths(stages_dir: Path) -> StagePaths:
    """Derive every stage output directory from the stages dir."""
    return StagePaths(
        raw_sources_dir=stages_dir / RAW_SOURCES_DIRNAME,
        source_words_dir=stages_dir / SOURCE_WORDS_DIRNAME,
        parsed_sources_dir=stages_dir / PARSED_SOURCES_DIRNAME,
        words_dir=stages_dir / WORDS_DIRNAME,
        base_lemmas_dir=stages_dir / BASE_LEMMAS_DIRNAME,
        relations_dir=stages_dir / WORD_RELATIONS_DIRNAME,
        derivations_dir=stages_dir / DERIVATIONAL_SEG_DIRNAME,
        compounds_dir=stages_dir / COMPOUNDS_DIRNAME,
        infl_seg_dir=stages_dir / INFLECTIONAL_SEG_DIRNAME,
        inventory_dir=stages_dir / MORPH_INVENTORY_DIRNAME,
    )


def _build_raw_sources(opts: PipelineOptions, paths: StagePaths) -> StageTask:
    """Bind stage 00a: export raw source files."""
    return partial(
        export_raw_sources,
        RawSourcesOptions(
            sources_dir=opts.sources_dir,
            downloads_dir=opts.downloads_dir,
            output_dir=paths.raw_sources_dir,
            workers=opts.workers,
            source_ids=opts.source_ids,
        ),
    )


def _build_source_words(opts: PipelineOptions, paths: StagePaths) -> StageTask:
    """Bind stage 00b: export per-source word lists."""
    return partial(
        export_source_words,
        SourceWordsOptions(
            sources_dir=opts.sources_dir,
            raw_dir=paths.raw_sources_dir,
            output_dir=paths.source_words_dir,
            workers=opts.workers,
        ),
    )


def _build_parsed_sources(
    opts: PipelineOptions, paths: StagePaths
) -> StageTask:
    """Bind stage 00c: parse downloaded source files."""
    return partial(
        parse_sources,
        ParsedSourcesOptions(
            sources_dir=opts.sources_dir,
            source_words_dir=paths.source_words_dir,
            output_dir=paths.parsed_sources_dir,
            workers=opts.workers,
            source_ids=opts.source_ids,
        ),
    )


def _build_words(opts: PipelineOptions, paths: StagePaths) -> StageTask:
    """Bind stage 01: collect the word inventory."""
    return partial(
        collect_words,
        WordsOptions(
            sources_dir=opts.sources_dir,
            downloads_dir=opts.downloads_dir,
            output_dir=paths.words_dir,
            workers=opts.workers,
            parsed_sources_dir=paths.parsed_sources_dir,
        ),
    )


def _build_word_relations(
    opts: PipelineOptions, paths: StagePaths
) -> StageTask:
    """Bind stage 02: build word relation tables."""
    return partial(
        build_word_relations,
        WordRelationsOptions(
            words_dir=paths.words_dir,
            sources_dir=opts.sources_dir,
            downloads_dir=opts.downloads_dir,
            output_dir=paths.relations_dir,
            workers=opts.workers,
            parsed_sources_dir=paths.parsed_sources_dir,
        ),
    )


def _build_base_lemmas(opts: PipelineOptions, paths: StagePaths) -> StageTask:
    """Bind stage 03a: collect base lemmas."""
    return partial(
        collect_base_lemmas,
        BaseLemmasOptions(
            words_dir=paths.words_dir,
            sources_dir=opts.sources_dir,
            output_dir=paths.base_lemmas_dir,
        ),
    )


def _build_derivations(opts: PipelineOptions, paths: StagePaths) -> StageTask:
    """Bind stage 03b: segment derivational forms."""
    return partial(
        segment_derivations,
        DerivationalSegmentationOptions(
            sources_dir=opts.sources_dir,
            word_relations_dir=paths.relations_dir,
            output_dir=paths.derivations_dir,
        ),
    )


def _build_compounds(opts: PipelineOptions, paths: StagePaths) -> StageTask:
    """Bind stage 03c: detect compound words."""
    return partial(
        detect_compounds,
        CompoundDetectionOptions(
            sources_dir=opts.sources_dir,
            derivations_seg_dir=paths.derivations_dir,
            word_relations_dir=paths.relations_dir,
            output_dir=paths.compounds_dir,
        ),
    )


def _build_inflections(opts: PipelineOptions, paths: StagePaths) -> StageTask:
    """Bind stage 03d: segment inflectional forms."""
    return partial(
        segment_inflections,
        InflectionalSegmentationOptions(
            sources_dir=opts.sources_dir,
            word_relations_dir=paths.relations_dir,
            derivations_seg_dir=paths.derivations_dir,
            compounds_dir=paths.compounds_dir,
            output_dir=paths.infl_seg_dir,
        ),
    )


def _build_inventory(opts: PipelineOptions, paths: StagePaths) -> StageTask:
    """Bind stage 04: build the morph inventory."""
    return partial(
        build_morph_inventory,
        MorphInventoryOptions(
            sources_dir=opts.sources_dir,
            base_lemmas_dir=paths.base_lemmas_dir,
            word_relations_dir=paths.relations_dir,
            derivations_seg_dir=paths.derivations_dir,
            compounds_dir=paths.compounds_dir,
            inflections_seg_dir=paths.infl_seg_dir,
            parsed_sources_dir=paths.parsed_sources_dir,
            output_dir=paths.inventory_dir,
        ),
    )


_BUILDERS: dict[str, StageBuilder] = {
    "00a": _build_raw_sources,
    "00b": _build_source_words,
    "00c": _build_parsed_sources,
    "01": _build_words,
    "02": _build_word_relations,
    "03a": _build_base_lemmas,
    "03b": _build_derivations,
    "03c": _build_compounds,
    "03d": _build_inflections,
    "04": _build_inventory,
}


def stage_tasks(opts: PipelineOptions) -> tuple[StageTask, ...]:
    """Bind individual stage functions to the shared paths."""
    paths = _stage_paths(opts.stages_dir)
    return tuple(_BUILDERS[stage](opts, paths) for stage in STAGES)
