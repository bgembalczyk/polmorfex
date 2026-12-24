"""Reader for the OJiKM youth slang quotation corpus."""

from typing import TYPE_CHECKING, ClassVar, override

from polmorfex.readers.base.functions import json_values
from polmorfex.readers.base.reader import Reader
from polmorfex.source_modules._families.token_corpora.adapter import tokens

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.readers.base.entry import Entry


class OjikmKorpusReader(Reader):
    """Reader for the OJiKM youth slang quotation corpus."""

    source_id = "ojikm_korpus"
    files: ClassVar[tuple[str, ...]] = ("units.jsonl",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield running tokens from OJiKM quotation contexts."""
        for unit in json_values(self.paths[0]):
            yield from tokens(unit["context"])
