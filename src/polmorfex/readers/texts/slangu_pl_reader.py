"""Reader for the Slangu.pl slang dictionary snapshot."""

from typing import ClassVar

from polmorfex.readers.base.slang_dictionary_reader import (
    SlangDictionaryReader,
)


class SlanguPlReader(SlangDictionaryReader):
    """Reader for the Slangu.pl slang dictionary snapshot."""

    source_id = "slangu_pl"
    files: ClassVar[tuple[str, ...]] = ("entries.jsonl",)
