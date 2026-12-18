"""The ``BaseLemmasResult`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class BaseLemmasResult:
    """Summary of a completed base-lemma collection."""

    data_path: Path
    sample_path: Path
    summary_path: Path
    total_unique: int
    sample_rows: int
    elapsed_seconds: float
