"""The ``_Boundaries`` class."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class _Boundaries:
    pref_ends: frozenset[int]
    suf_starts: frozenset[int]
    pref_cuts: frozenset[int]
    suf_at: dict[int, frozenset[str]]
    direct_cuts: tuple[tuple[str, int], ...]
