"""Notes class of the Kaikki PL related cleanup package."""

from dataclasses import dataclass


@dataclass(slots=True)
class RelatedNotes:
    """Counters for retained edge-case references in ``related``."""

    self_references: int = 0
