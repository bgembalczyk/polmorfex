"""The ``_Pair`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.core.morphology import (
        Split,
        SplitReason,
    )


@dataclass(frozen=True, slots=True)
class _Pair:
    word: str
    base: str
    relation: str
    morpheme: str
    affix_type: str
    split: Split | SplitReason
    sources: int
