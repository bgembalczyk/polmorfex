"""Readers for Kaikki Wiktionary JSONL editions."""

import gzip
import json
from typing import TYPE_CHECKING, ClassVar, override

from polmorfex.readers.base import Reader
from polmorfex.readers.lexical.functions import kaikki_entry

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.readers.base import Entry


class KaikkiReader(Reader):
    """Shared base for Kaikki Wiktionary JSONL editions."""

    form_source: ClassVar[str | None] = None
    lists: ClassVar[tuple[str, ...]] = ()

    @override
    def read(self) -> Iterator[Entry]:
        """Yield entries parsed from a Kaikki Wiktionary dump."""
        with gzip.open(self.paths[0], "rt", encoding="utf-8") as handle:
            for line in handle:
                yield from kaikki_entry(
                    json.loads(line), self.form_source, self.lists
                )
