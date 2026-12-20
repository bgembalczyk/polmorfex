"""The shared record of one occurrence of a word."""

from typing import NamedTuple


class Entry(NamedTuple):
    """One occurrence of a word; empty fields say nothing."""

    form: str
    lemma: str = ""
    pos: str = ""
    name_type: str = ""
    qualifiers: str = ""
    segmentation: str = ""
    affix: str = ""
    token: bool = False  # a running word of a corpus, counted
    formation: str = ""  # base and formants, joined by "+"
    origin: str = ""  # codes of the languages it was borrowed from
    # ``(word, other word, relation)``, which need not name ``form``
    links: tuple[tuple[str, str, str], ...] = ()
    # Original groups and annotations used by morphological analysis.
    inflection: tuple[tuple[str, ...], int, str] | None = None
    base_pos: str = ""
    # What a source put after ``:`` in a lemma to tell homonyms apart.
    homonym: str = ""
