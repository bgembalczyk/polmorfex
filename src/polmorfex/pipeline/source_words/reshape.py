"""``Reshape`` of the ``source_words`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline import lifted_tables

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from polmorfex.pipeline.token_rows import TokenRows
    from polmorfex.pipeline.types import Row, Splitter
    from polmorfex.pipeline.word_extraction import Record


@dataclass(frozen=True, slots=True)
class Reshape:
    """How a source's table differs from its Stage 00a table.

    The functions take the Stage 00a summary of the table.
    """

    columns: Callable[[dict[str, Any]], list[str]]
    json_columns: Callable[[dict[str, Any]], list[str]]
    splitter: Callable[[str], Splitter]
    described: Callable[[dict[str, Any]], dict[str, Any]]
    tokens: TokenRows | None = None
    partition: str | None = None

    @classmethod
    def lifted(
        cls,
        source: str,
        tokens: TokenRows | None = None,
        partition: str | None = None,
    ) -> Reshape:
        """Return the reshape of a source in ``LIFTS``."""

        def lift(table: dict[str, Any]) -> lifted_tables.Lift:
            """Return the lift definition of the source's table."""
            return lifted_tables.lift_of(source, table["path"])

        return cls(
            lambda table: lift(table).columns_of(table["columns"]),
            lambda table: lift(table).json_columns_of(
                table["columns"], table["json_columns"]
            ),
            lambda path: lifted_tables.splitter(source, path),
            lambda table: lift(table).describe(table["columns"]),
            tokens,
            partition,
        )

    def export_columns(self, table: dict[str, Any]) -> list[str]:
        """Return the columns of the exported rows of ``table``."""
        columns = self.columns(table)
        if self.tokens:
            columns = self.tokens.columns_of(columns)
        return columns

    def describe(self, table: dict[str, Any]) -> dict[str, Any]:
        """Return the summary part that describes the reshaped table."""
        if self.tokens:
            return self.tokens.describe()
        return self.described(table)

    def rows_for(
        self,
        record: Record,
        number: int,
        split: Splitter,
        columns: Sequence[str],
    ) -> list[Row]:
        """Return the rows of ``record`` in the sentence ``number``."""
        cells = split(record.cells)
        if self.tokens:
            cells = {name: cells[name] for name in columns}
            return self.tokens.explode(cells, number)
        return [cells]
