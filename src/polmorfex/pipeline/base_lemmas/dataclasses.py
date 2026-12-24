"""Dataclasses of the ``base_lemmas`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.paths import (
    DEFAULT_BASE_LEMMAS_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORDS_DIR,
)
from polmorfex.pipeline.stage_result import StageResult

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class BaseLemmasOptions:
    """Paths and parameters for the base-lemma collection."""

    words_dir: Path = DEFAULT_WORDS_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    output_dir: Path = DEFAULT_BASE_LEMMAS_DIR
    sample_modulus: int = SAMPLE_MODULUS


@dataclass(frozen=True, slots=True)
class BaseLemmasResult(StageResult):
    """Summary of a completed base-lemma collection."""

    data_path: Path
    sample_path: Path
    total_unique: int
    sample_rows: int
