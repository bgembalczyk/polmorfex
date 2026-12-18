"""The ``TypedSpan`` class."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TypedSpan:
    """Character span inside a base lemma with its morph role."""

    start: int
    end: int
    role: str
    canonical: str = ""
