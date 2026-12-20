"""Data classes for managed pipeline runs."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class StageSpec:
    """Expected stage path, identity and execution settings."""

    stage: str
    path: Path
    parameters: dict[str, object]
    workers: int | None
    code: str
