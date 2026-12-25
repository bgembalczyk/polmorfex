"""The normalized entry of Stage 00c."""

from typing import TYPE_CHECKING, NamedTuple

from polmorfex.core.morphology import canonical_word
from polmorfex.core.nested_values import to_arrow
from polmorfex.pipeline.normalized_words.registry import ADAPTERS
from polmorfex.pipeline.parsed_parquet.constants import (
    ENTRY_COLUMNS,
    PROVENANCE,
)
from polmorfex.readers.base.entry import NESTED

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.pipeline.lifted_tables.row import Row
    from polmorfex.pipeline.types import ParquetRow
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

    def parquet_row(self, source: str) -> ParquetRow:
        """Keep native Unicode and nested values."""
        entry, origin = self
        return (
            *(
                to_arrow(value) if name in NESTED else value
                for name, value in zip(ENTRY_COLUMNS, entry, strict=True)
            ),
            canonical_word(entry.form),
            canonical_word(entry.lemma),
            source,
            origin["source_table"],
            origin["source_field"],
        )
