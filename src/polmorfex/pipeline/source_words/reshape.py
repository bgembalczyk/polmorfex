"""``Reshape`` and ``lifted`` of the ``source_words`` stage."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline import lifted_tables

if TYPE_CHECKING:
    from collections.abc import Callable

    from polmorfex.pipeline.token_rows import TokenRows


@dataclass(frozen=True, slots=True)
class Reshape:
    """How a source's table differs from its Stage 00a table.

    The functions take the Stage 00a summary of the table.
    """

    columns: Callable[[dict[str, Any]], list[str]]
    json_columns: Callable[[dict[str, Any]], list[str]]
    splitter: Callable[[str], Callable[[dict[str, str]], dict[str, str]]]
    described: Callable[[dict[str, Any]], dict[str, Any]]
    tokens: TokenRows | None = None
    partition: str | None = None


def lifted(
    source: str,
    tokens: TokenRows | None = None,
    partition: str | None = None,
) -> Reshape:
    """Return the reshape of a source in ``LIFTS``."""

    def lift(table: dict[str, Any]) -> lifted_tables.Lift:
        return lifted_tables.lift_of(source, table["path"])

    return Reshape(
        lambda table: lift(table).columns_of(table["columns"]),
        lambda table: lift(table).json_columns_of(
            table["columns"], table["json_columns"]
        ),
        lambda path: lifted_tables.splitter(source, path),
        lambda table: lift(table).describe(table["columns"]),
        tokens,
        partition,
    )
