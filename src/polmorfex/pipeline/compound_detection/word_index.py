"""The ``_WordIndex`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.pipeline.compound_detection.types import ParentRel


@dataclass(frozen=True, slots=True)
class WordIndex:
    """Known splits and parent relations of the words, for lookup."""

    pref_splits: dict[str, tuple[str, str]]
    suf_splits: dict[str, tuple[str, str]]
    known: frozenset[str]
    parents_02: dict[str, tuple[ParentRel, ...]]
