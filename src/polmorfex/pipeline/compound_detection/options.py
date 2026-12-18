"""The ``CompoundDetectionOptions`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import (
    DEFAULT_COMPOUNDS_DIR,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
)

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class CompoundDetectionOptions:
    """Paths and parameters for compound detection."""

    derivations_seg_dir: Path = DEFAULT_DERIVATIONAL_SEG_DIR
    word_relations_dir: Path | None = DEFAULT_WORD_RELATIONS_DIR
    output_dir: Path = DEFAULT_COMPOUNDS_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    sample_modulus: int = 10
    min_stem_length: int = 3
    zero_interfix: bool = False
