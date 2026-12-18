"""The ``_BoundaryAcc`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections import defaultdict


@dataclass(slots=True)
class BoundaryAcc:
    """Mutable accumulator of the boundaries of one word."""

    pref_ends: set[int]
    suf_starts: set[int]
    pref_cuts: set[int]
    suf_at: defaultdict[int, set[str]]
