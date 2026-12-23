"""Reader for English-to-Polish IT borrowings."""

from typing import TYPE_CHECKING, ClassVar, override

from polmorfex.readers.base import Reader, cells
from polmorfex.source_modules.it_english_borrowings.functions import (
    it_borrowing_entries,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.readers.base import Entry


class ItEnglishBorrowingsReader(Reader):
    """Reader for English-to-Polish IT borrowings."""

    source_id = "it_english_borrowings"
    files: ClassVar[tuple[str, ...]] = ("borrowings.tsv",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield IT loanwords and Polish equivalents."""
        for _, polonized, equivalent in cells(self.paths[0]):
            for entry, _ in it_borrowing_entries(polonized, equivalent):
                yield entry
