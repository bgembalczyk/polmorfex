"""Reader for M. Zabawa's English lexical loans table."""

from typing import TYPE_CHECKING, ClassVar, override

from polmorfex.readers.base import Reader, cells
from polmorfex.source_modules.zabawa_english_loans.functions import (
    loan_entries,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.readers.base import Entry


class ZabawaEnglishLoansReader(Reader):
    """Reader for M. Zabawa's English lexical loans table."""

    source_id = "zabawa_english_loans"
    files: ClassVar[tuple[str, ...]] = ("loans.tsv",)

    @override
    def read(self) -> Iterator[Entry]:
        """Yield English loanwords from ``loans.tsv``."""
        for row in cells(self.paths[0]):
            yield from loan_entries(row[0])
