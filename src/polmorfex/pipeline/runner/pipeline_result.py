"""Result of a full pipeline run."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from polmorfex.pipeline.parsed_sources import ParsedSourcesResult
    from polmorfex.pipeline.runner.protocols import StageResult
    from polmorfex.pipeline.word_relations import WordRelationsResult
    from polmorfex.pipeline.words import WordsResult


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
