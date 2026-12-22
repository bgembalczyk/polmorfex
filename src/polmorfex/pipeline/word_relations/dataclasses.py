"""Dataclasses of the ``word_relations`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.constants import SAMPLE_MODULUS
from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_PARSED_SOURCES_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
    DEFAULT_WORDS_DIR,
)

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.core.types import Pair
    from polmorfex.readers import Entry


@dataclass(frozen=True, slots=True)
class WordRelationsOptions:
    """Paths and sampling parameters for the word relations."""

    words_dir: Path = DEFAULT_WORDS_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = DEFAULT_WORD_RELATIONS_DIR
    inflection_sample_modulus: int = SAMPLE_MODULUS
    identity_sample_modulus: int = SAMPLE_MODULUS
    proper_name_sample_modulus: int = SAMPLE_MODULUS
    archaic_sample_modulus: int = SAMPLE_MODULUS
    dialect_sample_modulus: int = SAMPLE_MODULUS
    rare_sample_modulus: int = SAMPLE_MODULUS
    polimorf_conflict_sample_modulus: int = SAMPLE_MODULUS
    multi_lemma_sample_modulus: int = SAMPLE_MODULUS
    derivation_sample_modulus: int = SAMPLE_MODULUS
    ambiguous_sample_modulus: int = SAMPLE_MODULUS
    relation_sample_modulus: int = SAMPLE_MODULUS
    workers: int | None = None
    parsed_sources_dir: Path = DEFAULT_PARSED_SOURCES_DIR


@dataclass(frozen=True, slots=True)
class UnifiedWorkerChunk:
    """Outputs produced by one worker in the unified Stage 02 scan."""

    source_id: str
    inflection_spill: Path | None
    morphynet_rows: list[tuple[str, ...]]
    wfn_links: list[Pair]
    affix_entries: list[Entry]
