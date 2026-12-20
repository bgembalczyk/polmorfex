"""Dataclasses of the ``compound_detection`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.paths import (
    DEFAULT_COMPOUNDS_DIR,
    DEFAULT_DERIVATIONAL_SEG_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
)

if TYPE_CHECKING:
    from collections import defaultdict
    from pathlib import Path

# Local type aliases to avoid circular imports
if TYPE_CHECKING:
    ParentRel = tuple[str, str, str]  # base_lemma, morpheme, affix_type


@dataclass(frozen=True, slots=True)
class Boundaries:
    """Frozen boundary positions collected for one word."""

    pref_ends: frozenset[int]
    suf_starts: frozenset[int]
    pref_cuts: frozenset[int]
    suf_at: dict[int, frozenset[str]]
    direct_cuts: tuple[tuple[str, int], ...]


@dataclass(slots=True)
class BoundaryAcc:
    """Mutable accumulator of the boundaries of one word."""

    pref_ends: set[int]
    suf_starts: set[int]
    pref_cuts: set[int]
    suf_at: defaultdict[int, set[str]]


@dataclass(frozen=True, slots=True)
class ChainConfig:
    """Stems and limits used to find a compound chain."""

    first_stems: frozenset[str]
    last_stems: frozenset[str]
    continue_stems: frozenset[str]
    interfixes: tuple[str, ...]
    min_stem_length: int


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


@dataclass(frozen=True, slots=True)
class WordIndex:
    """Known splits and parent relations of the words, for lookup."""

    pref_splits: dict[str, tuple[str, str]]
    suf_splits: dict[str, tuple[str, str]]
    known: frozenset[str]
    parents_02: dict[str, tuple[ParentRel, ...]]


@dataclass(frozen=True, slots=True)
class CompoundPaths:
    """Output paths prepared for the compound detection tables."""

    out: Path
    words_path: Path
    summary_path: Path
    compounds_o_path: Path
    compounds_other_path: Path


@dataclass(frozen=True, slots=True)
class MorphologyData:
    """Morphology data loaded once for compound detection."""

    pref_splits: dict[str, tuple[str, str]]
    suf_splits: dict[str, tuple[str, str]]
    per_table: dict[str, int]
    words: set[str]
    known: frozenset[str]
    index: WordIndex
    o_stems: frozenset[str]
    word_stems: frozenset[str]
    masks: dict[str, int]


@dataclass(frozen=True, slots=True)
class CompoundRows:
    """Compound rows found for the two interfix configurations."""

    compounds_o: list[str]
    compounds_other: list[str]
