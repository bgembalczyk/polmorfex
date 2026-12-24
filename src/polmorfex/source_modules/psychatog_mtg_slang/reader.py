"""Reader for the Psychatog.pl Magic: the Gathering slang page."""

from typing import TYPE_CHECKING, ClassVar, override

from polmorfex.readers.base.functions import json_values
from polmorfex.readers.base.reader import Reader
from polmorfex.source_modules.psychatog_mtg_slang.functions import (
    wordpress_tokens,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.readers.base.entry import Entry


class PsychatogMtgSlangReader(Reader):
    """Reader for the Psychatog.pl Magic: the Gathering slang page."""

    source_id = "psychatog_mtg_slang"
    files: ClassVar[tuple[str, ...]] = ("page.json",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield tokens from rendered WordPress HTML."""
        for page in json_values(self.paths[0]):
            yield from wordpress_tokens(page["content"]["rendered"])
