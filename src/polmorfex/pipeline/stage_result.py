"""Common base class for pipeline stage results."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class StageResult:
    """Fields shared by the result of every pipeline stage."""

    summary_path: Path
    elapsed_seconds: float
