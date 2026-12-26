"""One row of a source table with its sample key."""

from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from polmorfex.pipeline.lifted_tables.row import Row


class SourceRow(NamedTuple):
    """A row, the key of its record and its per-source context."""

    key: str
    row: Row
    context: object = None
