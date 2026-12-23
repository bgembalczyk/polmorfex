"""The reader of kaikki_plwiktionary."""

from typing import ClassVar

from polmorfex.readers.lexical.constants import PL_LISTS
from polmorfex.readers.lexical.kaikki_reader import KaikkiReader


class KaikkiPlWiktionaryReader(KaikkiReader):
    """Reader for Polish Wiktionary (Kaikki extract)."""

    source_id = "kaikki_plwiktionary"
    files: ClassVar[tuple[str, ...]] = ("plwiktionary-pl.jsonl.gz",)
    form_source: ClassVar[str | None] = "declension"
    lists: ClassVar[tuple[str, ...]] = PL_LISTS
