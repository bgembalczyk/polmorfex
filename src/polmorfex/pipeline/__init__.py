"""Domain-named steps and runner of the polmorfex pipeline."""

from polmorfex.pipeline.base_lemmas import (
    BaseLemmasOptions,
    BaseLemmasResult,
    collect_base_lemmas,
)
from polmorfex.pipeline.compound_detection import (
    CompoundDetectionOptions,
    CompoundDetectionResult,
    detect_compounds,
    find_compound_chain,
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
from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    RawSourcesResult,
    export_raw_sources,
)
from polmorfex.pipeline.runner import (
    PipelineOptions,
    PipelineResult,
    run_pipeline,
)
from polmorfex.pipeline.types import Chain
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

__all__ = [
    "BaseLemmasOptions",
    "BaseLemmasResult",
    "Chain",
    "CompoundDetectionOptions",
    "CompoundDetectionResult",
    "DerivationalSegmentationOptions",
    "DerivationalSegmentationResult",
    "InflectionalSegmentationOptions",
    "InflectionalSegmentationResult",
    "MorphInventoryOptions",
    "MorphInventoryResult",
    "ParsedSourcesOptions",
    "ParsedSourcesResult",
    "PipelineOptions",
    "PipelineResult",
    "RawSourcesOptions",
    "RawSourcesResult",
    "WordRelationsOptions",
    "WordRelationsResult",
    "WordsOptions",
    "WordsResult",
    "build_morph_inventory",
    "build_word_relations",
    "collect_base_lemmas",
    "collect_words",
    "detect_compounds",
    "export_raw_sources",
    "find_compound_chain",
    "parse_sources",
    "run_pipeline",
    "segment_derivations",
    "segment_inflections",
]
