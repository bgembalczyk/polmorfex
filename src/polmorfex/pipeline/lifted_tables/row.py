"""The cells of one record of Stage 00b."""

from typing import TYPE_CHECKING

from polmorfex.core.functions import split_tsv_line

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


class Row(dict[str, str]):
    """The cells of one record of Stage 00b, keyed by column name."""

    @classmethod
    def read(cls, path: Path) -> Iterator[Row]:
        """Yield the records of the Stage 00b TSV file at ``path``."""
        with path.open(encoding="utf-8") as handle:
            header = split_tsv_line(next(handle))
            yield from (
                cls(zip(header, split_tsv_line(line), strict=True))
                for line in handle
            )
