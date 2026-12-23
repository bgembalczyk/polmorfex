"""The reader of wiktionary_prefixes."""

from typing import ClassVar

from polmorfex.readers.lexical.wiktionary_affix_reader import (
    WiktionaryAffixReader,
)


class WiktionaryPrefixesReader(WiktionaryAffixReader):
    """Reader for the Wiktionary Polish prefixes table."""

    source_id = "wiktionary_prefixes"
    files: ClassVar[tuple[str, ...]] = ("prefixes.tsv",)
    affix_kind_name = "prefix"
