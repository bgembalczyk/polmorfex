"""Reader for the Polish Youth Slang Classification dataset."""

from typing import TYPE_CHECKING, ClassVar, override

import pyarrow.parquet as pq

from polmorfex.readers.base.reader import Reader
from polmorfex.source_modules._families.slang_dictionaries.adapter import (
    slang_headword,
)
from polmorfex.source_modules._families.token_corpora.adapter import tokens

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.readers.base.entry import Entry


class PolishYouthSlangReader(Reader):
    """Reader for the Polish Youth Slang Classification dataset."""

    source_id = "polish_youth_slang_classification"
    files: ClassVar[tuple[str, ...]] = (
        "train.parquet",
        "validation.parquet",
        "test.parquet",
    )

    @override
    def read(self) -> Iterator[Entry]:
        """Yield slang headwords and running tokens from Parquet."""
        for path in self.paths:
            table = pq.read_table(path, columns=["słowo slangowe", "tekst"])
            for row in table.to_pylist():
                yield from slang_headword(row["słowo slangowe"] or "")
                yield from tokens(row["tekst"] or "")
