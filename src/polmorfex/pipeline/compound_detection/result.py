"""The ``CompoundDetectionResult`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class CompoundDetectionResult:
    """Summary of a completed compound detection."""

    words_path: Path
    compounds_o_path: Path
    compounds_other_path: Path
    summary_path: Path
    words: dict[str, int]
    compounds: dict[str, int]
    elapsed_seconds: float
