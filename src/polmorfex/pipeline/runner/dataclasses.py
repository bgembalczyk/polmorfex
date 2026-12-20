"""Data classes describing a full pipeline run."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_STAGES_DIR,
)

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.base_lemmas import BaseLemmasResult
    from polmorfex.pipeline.compound_detection import (
        CompoundDetectionResult,
    )
    from polmorfex.pipeline.derivational_segmentation import (
        DerivationalSegmentationResult,
    )
    from polmorfex.pipeline.inflectional_segmentation import (
        InflectionalSegmentationResult,
    )
    from polmorfex.pipeline.morph_inventory import MorphInventoryResult
    from polmorfex.pipeline.parsed_sources import ParsedSourcesResult
    from polmorfex.pipeline.runner.protocols import StageResult
    from polmorfex.pipeline.word_relations import WordRelationsResult
    from polmorfex.pipeline.words import WordsResult


@dataclass(frozen=True, slots=True)
class PipelineOptions:
    """Top-level paths and concurrency for a full pipeline run."""

    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    stages_dir: Path = DEFAULT_STAGES_DIR
    workers: int | None = None
    from_stage: str = "00"
    to_stage: str = "04"
    source_ids: frozenset[str] | None = None


@dataclass(frozen=True, slots=True)
class PipelineResult:
    """Completed stages with named access to stage results."""

    stages: dict[str, StageResult]
    elapsed_seconds: float

    @property
    def parsed_sources(self) -> ParsedSourcesResult:
        """Return the result of Stage 00c."""
        return cast("ParsedSourcesResult", self.stages["00c"])

    @property
    def words(self) -> WordsResult:
        """Return the result of Stage 01."""
        return cast("WordsResult", self.stages["01"])

    @property
    def word_relations(self) -> WordRelationsResult:
        """Return the result of Stage 02."""
        return cast("WordRelationsResult", self.stages["02"])

    @property
    def base_lemmas(self) -> BaseLemmasResult:
        """Return the result of Stage 03a."""
        return cast("BaseLemmasResult", self.stages["03a"])

    @property
    def derivations(self) -> DerivationalSegmentationResult:
        """Return the result of Stage 03b."""
        return cast("DerivationalSegmentationResult", self.stages["03b"])

    @property
    def compounds(self) -> CompoundDetectionResult:
        """Return the result of Stage 03c."""
        return cast("CompoundDetectionResult", self.stages["03c"])

    @property
    def inflections(self) -> InflectionalSegmentationResult:
        """Return the result of Stage 03d."""
        return cast("InflectionalSegmentationResult", self.stages["03d"])

    @property
    def morph_inventory(self) -> MorphInventoryResult:
        """Return the result of Stage 04."""
        return cast("MorphInventoryResult", self.stages["04"])
