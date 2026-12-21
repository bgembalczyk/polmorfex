"""Data classes for managed pipeline runs."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Self

from polmorfex.pipeline.run_manifest.functions import (
    code_fingerprint,
    stage_parameters,
)

if TYPE_CHECKING:
    from pathlib import Path

    from _typeshed import DataclassInstance


@dataclass(frozen=True, slots=True)
class StageSpec:
    """Expected stage path, identity and execution settings."""

    stage: str
    path: Path
    parameters: dict[str, object]
    workers: int | None
    code: str

    @classmethod
    def from_options(
        cls, stage: str, path: Path, options: DataclassInstance
    ) -> Self:
        """Build the stage spec from identifier, path and options."""
        return cls(
            stage,
            path,
            stage_parameters(options),
            getattr(options, "workers", None),
            code_fingerprint(stage),
        )
