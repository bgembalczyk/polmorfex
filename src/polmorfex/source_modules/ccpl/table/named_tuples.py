"""Named tuples of the ``ccpl_table`` stage."""

from typing import Any, NamedTuple


class Analysis(NamedTuple):
    """The one analysis of a token: its form, lemma and tag."""

    orth: str
    base: str
    ctag: str


class Past(NamedTuple):
    """The grammar of a past form of a verb, and its lemma."""

    number: str
    gender: str
    aspect: str
    base: str


class Found(NamedTuple):
    """A token of a broken document: its place and what it says."""

    sentence: int | None
    token: dict[str, Any]
    ns: bool
    analysed: bool
