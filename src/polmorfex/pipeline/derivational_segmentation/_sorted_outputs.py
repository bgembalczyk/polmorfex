"""The ``_SortedOutputs`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections import Counter


@dataclass(slots=True)
class _SortedOutputs:
    several: list[str]
    uncut: list[str]
    ambiguous: list[str]
    ambiguous_reasons: Counter[str]
