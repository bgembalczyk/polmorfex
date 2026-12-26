"""The result of exporting all tables of one source."""

from typing import Any, NamedTuple


class ExportedSource(NamedTuple):
    """Summaries and row counts of one exported source."""

    source: str
    tables: dict[str, dict[str, dict[str, Any]]]
    rows: int
    deferred: int
