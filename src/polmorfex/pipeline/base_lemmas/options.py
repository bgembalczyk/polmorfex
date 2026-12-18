"""The ``BaseLemmasOptions`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.constants import DEFAULT_SAMPLE_MODULUS
from polmorfex.core.paths import (
    DEFAULT_BASE_LEMMAS_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORDS_DIR,
)

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class BaseLemmasOptions:
    """Paths and parameters for the base-lemma collection."""

    words_dir: Path = DEFAULT_WORDS_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    output_dir: Path = DEFAULT_BASE_LEMMAS_DIR
    sample_modulus: int = DEFAULT_SAMPLE_MODULUS
