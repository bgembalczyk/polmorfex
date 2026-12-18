"""The ``_CutSets`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections import defaultdict


@dataclass(slots=True)
class CutSets:
    """Cut positions and source masks collected for the word pairs."""

    all_words: set[str]
    direct_prefix: defaultdict[str, set[int]]
    direct_suffix: defaultdict[str, set[int]]
    base_end: defaultdict[str, set[int]]
    wfn_bases: set[str]
    word_sources: defaultdict[str, int]
    direct_sources: defaultdict[str, int]
    base_sources: defaultdict[str, int]
