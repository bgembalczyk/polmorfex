"""Reader for the OJiKM youth slang dictionary."""

from typing import ClassVar

from polmorfex.source_modules._families.slang_dictionaries.reader import (
    SlangDictionaryReader,
)


class OjikmSlownikReader(SlangDictionaryReader):
    """Reader for the OJiKM youth slang dictionary."""

    source_id = "ojikm_slownik"
    files: ClassVar[tuple[str, ...]] = ("entries.jsonl",)
