"""One row of a source table with its sample key."""

from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from polmorfex.pipeline.ccpl_cleanup import CcplTokenContext
    from polmorfex.pipeline.lifted_tables.row import Row


class SourceRow(NamedTuple):
    """A row, the key of its record and its CCPL context."""

    key: str
    row: Row
    context: CcplTokenContext | None = None
