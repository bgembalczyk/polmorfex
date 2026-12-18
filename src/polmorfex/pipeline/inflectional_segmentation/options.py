"""The ``InflectionalSegmentationOptions`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import (
    DEFAULT_COMPOUNDS_DIR,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_INFLECTIONAL_SEG_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
)

if TYPE_CHECKING:
    from pathlib import Path
from polmorfex.pipeline.inflectional_segmentation.constants import (
    DEFAULT_ADVERB_MODULUS,
    DEFAULT_ALTERNATION_MODULUS,
    DEFAULT_MIN_ADVERB_STEM_LENGTH,
    DEFAULT_MIN_PREFIX_LEMMAS,
    DEFAULT_MIN_STEM_LENGTH,
    DEFAULT_NON_ALPHA_MODULUS,
    DEFAULT_PROPAGATED_MODULUS,
    DEFAULT_SEGMENTATION_MODULUS,
    DEFAULT_UNINFLECTED_MODULUS,
)


@dataclass(frozen=True, slots=True)
class InflectionalSegmentationOptions:
    """Paths and thresholds for inflectional segmentation."""

    word_relations_dir: Path = DEFAULT_WORD_RELATIONS_DIR
    derivations_seg_dir: Path = DEFAULT_DERIVATIONAL_SEG_DIR
    compounds_dir: Path = DEFAULT_COMPOUNDS_DIR
    output_dir: Path = DEFAULT_INFLECTIONAL_SEG_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    min_prefix_lemmas: int = DEFAULT_MIN_PREFIX_LEMMAS
    min_clitic_lemmas: int = DEFAULT_MIN_PREFIX_LEMMAS
    min_stem_length: int = DEFAULT_MIN_STEM_LENGTH
    min_adverb_stem_length: int = DEFAULT_MIN_ADVERB_STEM_LENGTH
    segmentation_sample_modulus: int = DEFAULT_SEGMENTATION_MODULUS
    proper_sample_modulus: int = DEFAULT_SEGMENTATION_MODULUS
    propagated_sample_modulus: int = DEFAULT_PROPAGATED_MODULUS
    adverb_sample_modulus: int = DEFAULT_ADVERB_MODULUS
    uninflected_sample_modulus: int = DEFAULT_UNINFLECTED_MODULUS
    alternation_sample_modulus: int = DEFAULT_ALTERNATION_MODULUS
    non_alpha_sample_modulus: int = DEFAULT_NON_ALPHA_MODULUS
