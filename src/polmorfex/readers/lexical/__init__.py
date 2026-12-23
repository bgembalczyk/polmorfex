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
    KORBA_MORPH_SUFFIX,
    PL_LISTS,
    TEI_NS,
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
from polmorfex.readers.lexical.kaikki_reader import (
    KaikkiEnWiktionaryReader,
    KaikkiPlWiktionaryReader,
    KaikkiReader,
)
from polmorfex.readers.lexical.parsers import (
    RICH_PARSERS,
    parse_tab,
    parse_tab_rich,
)
from polmorfex.readers.lexical.source_input import (
    SourceInput,
    split_input,
    split_zip_members,
)
from polmorfex.readers.lexical.source_input_reader import SourceInputReader
from polmorfex.readers.lexical.tab_reader import (
    PolimorfReader,
    SgjpReader,
    TabReader,
)
from polmorfex.readers.lexical.wiktionary_affix_reader import (
    WiktionaryAffixReader,
    WiktionaryPrefixesReader,
    WiktionarySuffixesReader,
)

__all__ = [
    "CROSS_REFERENCE",
    "KAIKKI_AFFIXED",
    "KAIKKI_BORROWED",
    "KAIKKI_INFLECTION",
    "KAIKKI_LISTS",
    "KAIKKI_NOT_FORMS",
    "KAIKKI_POS",
    "KAIKKI_QUALIFIERS",
    "KAIKKI_SKIPPED",
    "KAIKKI_WORD_LISTS",
    "KORBA_MORPH_SUFFIX",
    "PL_LISTS",
    "RICH_PARSERS",
    "TEI_NS",
    "UPOS",
    "KaikkiEnWiktionaryReader",
    "KaikkiPlWiktionaryReader",
    "KaikkiReader",
    "PolimorfReader",
    "SgjpReader",
    "SourceInput",
    "SourceInputReader",
    "TabReader",
    "WiktionaryAffixReader",
    "WiktionaryPrefixesReader",
    "WiktionarySuffixesReader",
    "affix_kind",
    "etymology",
    "kaikki_entries",
    "kaikki_entry",
    "kaikki_links",
    "parse_tab",
    "parse_tab_rich",
    "qualifiers",
    "split_input",
    "split_zip_members",
    "wiktionary_affix_entries",
]
