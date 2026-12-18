"""The ``DerivPosIndex`` class."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DerivPosIndex:
    """Derivational ``source_pos``/``target_pos`` by lemma."""

    source_pos: dict[str, set[str]]
    target_pos: dict[str, set[str]]
