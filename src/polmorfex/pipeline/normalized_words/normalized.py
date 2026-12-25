"""The normalized entry of Stage 00c."""

from typing import TYPE_CHECKING, NamedTuple

from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.parsed_parquet.constants import PROVENANCE

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.pipeline.lifted_tables.row import Row
    from polmorfex.readers import Entry


class Normalized(NamedTuple):
    """A normalized entry with the provenance of its record."""

    entry: Entry
    origin: Row

    @classmethod
    def normalize_words(
        cls, source: str, rows: Iterable[Row]
    ) -> Iterator[Normalized]:
        """Yield entries and their record provenance from Stage 00b."""
        if source not in ADAPTERS:
            msg = f"No Stage 00c adapter for {source}"
            raise ValueError(msg)
        yield from ADAPTERS[source](rows)

    def sample_line(self, source: str) -> str:
        """Render a public sample row with the original TSV escaping."""
        values = (
            *self.entry.encode(source),
            *(self.origin[k] for k in PROVENANCE),
        )
        return "\t".join(values) + "\n"
