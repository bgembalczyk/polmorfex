"""The reader of kaikki_enwiktionary."""

from typing import ClassVar

from polmorfex.readers.lexical.constants import PL_LISTS
from polmorfex.readers.lexical.kaikki_reader import KaikkiReader


class KaikkiEnWiktionaryReader(KaikkiReader):
    """Reader for Polish entries in English Wiktionary (Kaikki)."""

    source_id = "kaikki_enwiktionary"
    files: ClassVar[tuple[str, ...]] = ("enwiktionary-pl.jsonl.gz",)
    lists: ClassVar[tuple[str, ...]] = (*PL_LISTS, "derived", "alt_of")
