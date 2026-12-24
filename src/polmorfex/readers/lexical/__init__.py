"""Reader classes and parsers for ``data/sources/lexical/`` sources."""

from polmorfex.readers.lexical.constants import (
    CROSS_REFERENCE,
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
    kaikki_entry,
    kaikki_links,
    qualifiers,
    wiktionary_affix_entries,
)
from polmorfex.readers.lexical.kaikki_reader import KaikkiReader
from polmorfex.readers.lexical.parsers import (
    DATA_OFFSETS,
    RICH_PARSERS,
    parse_tab,
    parse_tab_rich,
)
from polmorfex.readers.lexical.source_input import (
    SourceInput,
    split_input,
)
from polmorfex.readers.lexical.source_input_reader import SourceInputReader
from polmorfex.readers.lexical.tab_reader import TabReader
from polmorfex.readers.lexical.wiktionary_affix_reader import (
    WiktionaryAffixReader,
)

__all__ = [
    "CROSS_REFERENCE",
    "DATA_OFFSETS",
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
    "RICH_PARSERS",
    "UPOS",
    "KaikkiReader",
    "SourceInput",
    "SourceInputReader",
    "TabReader",
    "WiktionaryAffixReader",
    "affix_kind",
    "etymology",
    "kaikki_entries",
    "kaikki_entry",
    "kaikki_links",
    "parse_tab",
    "parse_tab_rich",
    "qualifiers",
    "split_input",
    "wiktionary_affix_entries",
]
