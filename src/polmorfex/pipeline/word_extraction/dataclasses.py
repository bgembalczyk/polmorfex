"""Data classes of the ``word_extraction`` stage."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Record:
    """One row of a raw source table."""

    file: str
    table: str
    number: int
    cells: dict[str, str]
