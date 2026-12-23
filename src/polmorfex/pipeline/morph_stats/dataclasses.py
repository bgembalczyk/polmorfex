"""Dataclasses of the ``morph_stats`` stage."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MorphPiece:
    """Single typed morph segment in a decomposed word."""

    morph: str
    role: str
    origin: str = ""
    canonical: str = ""


@dataclass(frozen=True, slots=True)
class WrittenMorphTables:
    """What writing the morph tables left for the stage summary."""

    tables: dict[str, dict[str, object]]
    inventory: dict[str, object]
    multi_role_morphs: int
