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
)
from polmorfex.pipeline.compound_detection.types import Chain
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
from polmorfex.pipeline.source_registry import (
    SOURCE_BINDINGS,
    SourceBinding,
    binding_for,
    bindings_with,
    validate_source_registry,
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

__all__ = [
    "SOURCE_BINDINGS",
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
    "SourceBinding",
    "WordRelationsOptions",
    "WordRelationsResult",
    "WordsOptions",
    "WordsResult",
    "binding_for",
    "bindings_with",
    "build_morph_inventory",
    "build_word_relations",
    "collect_base_lemmas",
    "collect_words",
    "detect_compounds",
    "export_raw_sources",
    "parse_sources",
    "run_pipeline",
    "segment_derivations",
    "segment_inflections",
    "validate_source_registry",
]
