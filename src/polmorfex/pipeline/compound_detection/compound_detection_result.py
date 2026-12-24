"""The ``CompoundDetectionResult`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.pipeline.stage_result import StageResult

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from polmorfex.pipeline.compound_detection.compound_paths import (
        CompoundPaths,
    )
    from polmorfex.pipeline.compound_detection.compound_rows import (
        CompoundRows,
    )
    from polmorfex.pipeline.compound_detection.morphology_data import (
        MorphologyData,
    )


@dataclass(frozen=True, slots=True)
class CompoundDetectionResult(StageResult):
    """Summary of a completed compound detection."""

    words_path: Path
    compounds_o_path: Path
    compounds_other_path: Path
    words: dict[str, int]
    compounds: dict[str, int]

    @classmethod
    def from_run(
        cls,
        paths: CompoundPaths,
        morph: MorphologyData,
        ordered: Sequence[str],
        rows: CompoundRows,
        elapsed_seconds: float,
    ) -> CompoundDetectionResult:
        """Assemble the result of a completed compound detection."""
        return cls(
            words_path=paths.words_path,
            compounds_o_path=paths.compounds_o_path,
            compounds_other_path=paths.compounds_other_path,
            summary_path=paths.summary_path,
            words=morph.per_table | {"total": len(ordered)},
            compounds=rows.counts(),
            elapsed_seconds=elapsed_seconds,
        )
