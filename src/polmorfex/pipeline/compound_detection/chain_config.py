"""The ``_ChainConfig`` class."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ChainConfig:
    """Stems and limits used to find a compound chain."""

    first_stems: frozenset[str]
    last_stems: frozenset[str]
    continue_stems: frozenset[str]
    interfixes: tuple[str, ...]
    min_stem_length: int
