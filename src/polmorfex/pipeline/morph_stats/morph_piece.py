"""The ``MorphPiece`` class."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MorphPiece:
    """Single typed morph segment in a decomposed word."""

    morph: str
    role: str
    origin: str = ""
    canonical: str = ""
