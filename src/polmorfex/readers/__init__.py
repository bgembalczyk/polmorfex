"""Per-source reader classes built on the ``Reader`` base class."""

from polmorfex.readers.base import (
    Entry,
    EntryReader,
    InflectionMeta,
    Parser,
    Reader,
    Record,
    RichParser,
    RichRecord,
    SlangDictionaryReader,
    coarse_pos,
    declared_files,
    json_values,
    lines,
    split_byte_ranges,
)
from polmorfex.readers.lexical import (
    KaikkiReader,
    SourceInput,
    SourceInputReader,
    TabReader,
    WiktionaryAffixReader,
    parse_tab,
    parse_tab_rich,
)
from polmorfex.readers.registry import READERS_BY_ID, readers
from polmorfex.readers.texts import MTG_ENTRY

__all__ = [
    "MTG_ENTRY",
    "READERS_BY_ID",
    "Entry",
    "EntryReader",
    "InflectionMeta",
    "KaikkiReader",
    "Parser",
    "Reader",
    "Record",
    "RichParser",
    "RichRecord",
    "SlangDictionaryReader",
    "SourceInput",
    "SourceInputReader",
    "TabReader",
    "WiktionaryAffixReader",
    "coarse_pos",
    "declared_files",
    "json_values",
    "lines",
    "parse_tab",
    "parse_tab_rich",
    "readers",
    "split_byte_ranges",
]
