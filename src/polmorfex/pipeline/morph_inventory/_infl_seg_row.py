"""The ``_InflSegRow`` class."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class _InflSegRow:
    word: str
    lemma: str
    prefix: str
    stem: str
    separator: str
    ending: str
    clitics_col: str
