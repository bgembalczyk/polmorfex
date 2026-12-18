"""The ``_Boundaries`` class."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Boundaries:
    """Frozen boundary positions collected for one word."""

    pref_ends: frozenset[int]
    suf_starts: frozenset[int]
    pref_cuts: frozenset[int]
    suf_at: dict[int, frozenset[str]]
    direct_cuts: tuple[tuple[str, int], ...]
