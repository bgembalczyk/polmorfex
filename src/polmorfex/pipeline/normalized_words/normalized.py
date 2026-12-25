"""The normalized entry of Stage 00c."""

from typing import TYPE_CHECKING, NamedTuple

from polmorfex.core.functions import split_tsv_line
from polmorfex.pipeline.normalized_words.registry import ADAPTERS

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.pipeline.types import Row
    from polmorfex.readers import Entry


class Normalized(NamedTuple):
    """A normalized entry with the provenance of its record."""

    entry: Entry
    origin: Row

    @classmethod
    def normalize_words(cls, source: str, path: Path) -> Iterator[Normalized]:
        """Yield entries and their record provenance from Stage 00b."""
        if source not in ADAPTERS:
            msg = f"No Stage 00c adapter for {source}"
            raise ValueError(msg)
        with path.open(encoding="utf-8") as handle:
            header = split_tsv_line(next(handle))
            rows = (
                dict(zip(header, split_tsv_line(line), strict=True))
                for line in handle
            )
            yield from ADAPTERS[source](rows)
