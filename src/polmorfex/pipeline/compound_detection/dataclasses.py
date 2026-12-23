"""Dataclasses of the ``compound_detection`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.paths import (
    DEFAULT_COMPOUNDS_DIR,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
)
from polmorfex.pipeline.compound_detection.chain_config import ChainConfig

if TYPE_CHECKING:
    from pathlib import Path

# Local type aliases to avoid circular imports
if TYPE_CHECKING:
    Chain = tuple[int, int, tuple[str, ...]]  # start, end, chain parts


def build_chain_configs(
    word_stems: frozenset[str],
    o_stems: frozenset[str],
    min_stem_length: int,
    zero_interfix: Literal[True, False],
) -> tuple[ChainConfig, ChainConfig]:
    """Prepare the -o- config and the remaining-interfix config."""
    return (
        ChainConfig.for_o(word_stems, o_stems, min_stem_length),
        ChainConfig.for_other_interfixes(
            word_stems, min_stem_length, zero_interfix
        ),
    )


@dataclass(frozen=True, slots=True)
class CompoundDetectionOptions:
    """Paths and parameters for compound detection."""

    derivations_seg_dir: Path = DEFAULT_DERIVATIONAL_SEG_DIR
    word_relations_dir: Path | None = DEFAULT_WORD_RELATIONS_DIR
    output_dir: Path = DEFAULT_COMPOUNDS_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    sample_modulus: int = SAMPLE_MODULUS
    min_stem_length: int = 3
    zero_interfix: bool = False
