"""Dataclasses of the ``derivational_segmentation`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.paths import (
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
)
from polmorfex.pipeline.stage_options import StageOptions

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class DerivationalSegmentationOptions(StageOptions):
    """Paths and sampling parameters for derivational segmentation."""

    word_relations_dir: Path = DEFAULT_WORD_RELATIONS_DIR
    output_dir: Path = DEFAULT_DERIVATIONAL_SEG_DIR
    sample_modulus: int = SAMPLE_MODULUS
    alternation_sample_modulus: int = SAMPLE_MODULUS
