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


class Merged(NamedTuple):
    """A merged verb form: how many tokens it holds and the token."""

    size: int
    token: dict[str, Any]


class MergedVerbs(NamedTuple):
    """Merged tokens of past and conditional forms and their ``ns``."""

    tokens: list[dict[str, Any]]
    follows: list[int]


class Recovered(NamedTuple):
    """A token of a broken document and whether it has analyses."""

    token: dict[str, Any]
    analysed: bool
