"""Hook over the tables written by the ``source_words`` stage.

A source which cleans its own tables registers a factory building the
cleaner from its raw records; the writers use it to clean rows, defer
broken values, name the sidecar columns and describe the metadata.
"""

from typing import TYPE_CHECKING, Protocol

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence
    from typing import Any

    from polmorfex.pipeline.item_deferral import DeferredItem

# The long tables of one record, as rows of TSV values.
type Tables = dict[str, list[tuple[str, ...]]]


class TableCleaner(Protocol):
    """Clean, defer and describe the tables of one source."""

    def columns(self, part: str, columns: Sequence[str]) -> list[str]:
        """Return the columns of a table after the cleanup."""

    def deferral(
        self, row: Mapping[str, str], *, redirect: bool
    ) -> tuple[str, tuple[str, ...]]:
        """Return why a whole row is deferred, and the columns."""

    def clean(
        self, row: Mapping[str, str], *, redirect: bool
    ) -> tuple[dict[str, str], Tables, list[DeferredItem]]:
        """Return a cleaned row, its long tables and deferred values."""

    def table_columns(self, name: str) -> tuple[str, ...]:
        """Return the columns of the sidecar table ``name``."""

    def apply_metadata(
        self, summary: dict[str, Any], tables: Mapping[str, dict[str, Any]]
    ) -> None:
        """Attach the long tables and how to read them back."""


type CleanerFactory = Callable[[Iterable[Mapping[str, str]]], TableCleaner]

TABLE_CLEANERS: SourceRegistry[CleanerFactory] = SourceRegistry(
    "TABLE_CLEANERS"
)
