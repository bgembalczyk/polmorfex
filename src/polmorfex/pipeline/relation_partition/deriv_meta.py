"""The ``DerivMeta`` class."""

from typing import NamedTuple


class DerivMeta(NamedTuple):
    """One derivational annotation of a pair."""

    morpheme: str
    affix_type: str
    source_pos: str
    target_pos: str
