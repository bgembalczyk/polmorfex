"""Parsing of the ``data/sources/lexical/`` sources."""

from polmorfex.readers.lexical.constants import (
    EN_LISTS,
    KAIKKI_AFFIXED,
    KAIKKI_BORROWED,
    KAIKKI_INFLECTION,
    KAIKKI_LISTS,
    KAIKKI_NOT_FORMS,
    KAIKKI_POS,
    KAIKKI_QUALIFIERS,
    KAIKKI_SKIPPED,
    KAIKKI_WORD_LISTS,
    PL_LISTS,
    UPOS,
)
from polmorfex.readers.lexical.functions import (
    affix_kind,
    etymology,
    kaikki_entries,
    kaikki_links,
    qualifiers,
    tab_entry,
    wiktionary_affix_entries,
)

__all__ = [
    "EN_LISTS",
    "KAIKKI_AFFIXED",
    "KAIKKI_BORROWED",
    "KAIKKI_INFLECTION",
    "KAIKKI_LISTS",
    "KAIKKI_NOT_FORMS",
    "KAIKKI_POS",
    "KAIKKI_QUALIFIERS",
    "KAIKKI_SKIPPED",
    "KAIKKI_WORD_LISTS",
    "PL_LISTS",
    "UPOS",
    "affix_kind",
    "etymology",
    "kaikki_entries",
    "kaikki_links",
    "qualifiers",
    "tab_entry",
    "wiktionary_affix_entries",
]
