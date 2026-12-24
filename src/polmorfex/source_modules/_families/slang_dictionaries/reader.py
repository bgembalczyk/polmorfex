"""Shared base for JSONL slang dictionaries with a ``headword``."""

from typing import TYPE_CHECKING, override

from polmorfex.readers.base.functions import json_values
from polmorfex.readers.base.reader import Reader
from polmorfex.source_modules._families.slang_dictionaries.adapter import (
    slang_headword,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.readers.base.entry import Entry


class SlangDictionaryReader(Reader):
    """Shared base for JSONL slang dictionaries with ``headword``."""

    @override
    def read(self) -> Iterator[Entry]:
        """Read headwords; definitions and examples describe them."""
        for entry in json_values(self.paths[0]):
            yield from slang_headword(entry["headword"])
