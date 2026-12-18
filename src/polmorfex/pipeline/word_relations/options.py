"""The ``WordRelationsOptions`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.paths import (
    DEFAULT_DOWNLOADS_DIR,
    DEFAULT_SOURCES_DIR,
    DEFAULT_WORD_RELATIONS_DIR,
    DEFAULT_WORDS_DIR,
)

if TYPE_CHECKING:
    from pathlib import Path

from polmorfex.pipeline.word_relations.constants import (
    DEFAULT_AMBIGUOUS_MODULUS,
    DEFAULT_ARCHAIC_MODULUS,
    DEFAULT_DERIVATION_MODULUS,
    DEFAULT_DIALECT_MODULUS,
    DEFAULT_IDENTITY_MODULUS,
    DEFAULT_INFLECTION_MODULUS,
    DEFAULT_MULTI_LEMMA_MODULUS,
    DEFAULT_POLIMORF_CONFLICT_MODULUS,
    DEFAULT_PROPER_NAME_MODULUS,
    DEFAULT_RARE_MODULUS,
    DEFAULT_RELATION_MODULUS,
)


@dataclass(frozen=True, slots=True)
class WordRelationsOptions:
    """Paths and sampling parameters for the word relations."""

    words_dir: Path = DEFAULT_WORDS_DIR
    sources_dir: Path = DEFAULT_SOURCES_DIR
    downloads_dir: Path = DEFAULT_DOWNLOADS_DIR
    output_dir: Path = DEFAULT_WORD_RELATIONS_DIR
    inflection_sample_modulus: int = DEFAULT_INFLECTION_MODULUS
    identity_sample_modulus: int = DEFAULT_IDENTITY_MODULUS
    proper_name_sample_modulus: int = DEFAULT_PROPER_NAME_MODULUS
    archaic_sample_modulus: int = DEFAULT_ARCHAIC_MODULUS
    dialect_sample_modulus: int = DEFAULT_DIALECT_MODULUS
    rare_sample_modulus: int = DEFAULT_RARE_MODULUS
    polimorf_conflict_sample_modulus: int = DEFAULT_POLIMORF_CONFLICT_MODULUS
    multi_lemma_sample_modulus: int = DEFAULT_MULTI_LEMMA_MODULUS
    derivation_sample_modulus: int = DEFAULT_DERIVATION_MODULUS
    ambiguous_sample_modulus: int = DEFAULT_AMBIGUOUS_MODULUS
    relation_sample_modulus: int = DEFAULT_RELATION_MODULUS
    workers: int | None = None
    parsed_sources_dir: Path | None = None
