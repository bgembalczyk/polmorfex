"""Reader for the 8TAGS Polish news sentence dataset."""

from typing import TYPE_CHECKING, ClassVar, override

from polmorfex.readers.base.functions import json_values
from polmorfex.readers.base.reader import Reader
from polmorfex.source_modules._families.token_corpora.adapter import tokens

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.readers.base.entry import Entry


class EightTagsReader(Reader):
    """Reader for the 8TAGS Polish news sentence dataset."""

    source_id = "8tags"
    files: ClassVar[tuple[str, ...]] = (
        "train.jsonl",
        "validation.jsonl",
        "test.jsonl",
    )

    @override
    def read(self) -> Iterator[Entry]:
        """Yield tokens from all 8TAGS splits."""
        for path in self.paths:
            for row in json_values(path):
                yield from tokens(row["sentence"])
