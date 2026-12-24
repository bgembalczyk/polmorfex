"""Reader for the Slangu.pl slang dictionary snapshot."""

from typing import ClassVar

from polmorfex.source_modules._families.slang_dictionaries.reader import (
    SlangDictionaryReader,
)


class SlanguPlReader(SlangDictionaryReader):
    """Reader for the Slangu.pl slang dictionary snapshot."""

    source_id = "slangu_pl"
    files: ClassVar[tuple[str, ...]] = ("entries.jsonl",)
