"""The reader of wiktionary_suffixes."""

from typing import ClassVar

from polmorfex.readers.lexical.wiktionary_affix_reader import (
    WiktionaryAffixReader,
)


class WiktionarySuffixesReader(WiktionaryAffixReader):
    """Reader for the Wiktionary Polish suffixes table."""

    source_id = "wiktionary_suffixes"
    files: ClassVar[tuple[str, ...]] = ("suffixes.tsv",)
    affix_kind_name = "suffix"
