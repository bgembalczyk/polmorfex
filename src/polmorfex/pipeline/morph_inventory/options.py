"""The ``MorphInventoryOptions`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import (
    DEFAULT_BASE_LEMMAS_DIR,
    DEFAULT_COMPOUNDS_DIR,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_INFLECTIONAL_SEG_DIR,
    DEFAULT_MORPH_INVENTORY_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
)

if TYPE_CHECKING:
    from pathlib import Path
from polmorfex.pipeline.morph_inventory.constants import (
    DEFAULT_STEM_SAMPLE_MODULUS,
    DEFAULT_WORD_SAMPLE_MODULUS,
)


@dataclass(frozen=True, slots=True)
class MorphInventoryOptions:
    """Paths and sampling parameters for the morph inventory."""

    base_lemmas_dir: Path = DEFAULT_BASE_LEMMAS_DIR
    word_relations_dir: Path = DEFAULT_WORD_RELATIONS_DIR
    derivations_seg_dir: Path = DEFAULT_DERIVATIONAL_SEG_DIR
    compounds_dir: Path = DEFAULT_COMPOUNDS_DIR
    inflections_seg_dir: Path = DEFAULT_INFLECTIONAL_SEG_DIR
    output_dir: Path = DEFAULT_MORPH_INVENTORY_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    # Stage 00b, where the manual boundaries are; ``None`` skips them.
    source_words_dir: Path | None = None
    word_sample_modulus: int = DEFAULT_WORD_SAMPLE_MODULUS
    stem_sample_modulus: int = DEFAULT_STEM_SAMPLE_MODULUS
