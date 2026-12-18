"""The ``_InflSegRow`` class."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class InflSegRow:
    """One row of an inflectional segmentation table."""

    word: str
    lemma: str
    prefix: str
    stem: str
    separator: str
    ending: str
    clitics_col: str
