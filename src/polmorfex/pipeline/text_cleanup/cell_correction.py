"""The cell-correction class of the text-cleanup package."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CellCorrection:
    """An explicit fix of one cell, and where the new value is from."""

    key: str
    column: str
    old: str
    new: str
    source: str
