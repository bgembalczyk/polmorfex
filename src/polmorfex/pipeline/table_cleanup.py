"""Hook over the tables written by the ``source_words`` stage.

A source which cleans its own tables registers a factory building the
cleaner from its raw records; the writers use it to clean rows, defer
broken values, name the sidecar columns and describe the metadata.
"""

from typing import TYPE_CHECKING, Protocol

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence
    from contextlib import ExitStack
    from pathlib import Path
    from typing import Any

    from polmorfex.pipeline.item_deferral import DeferredItem
    from polmorfex.pipeline.source_words.table_writers import (
        pl_cleanup_writers,
    )
    from polmorfex.pipeline.source_words.table_writers.column_layout import (
        ColumnLayout,
    )
    from polmorfex.pipeline.source_words.table_writers.table_files import (
        TableFiles,
    )

# The long tables of one record, as rows of TSV values.
type Tables = dict[str, list[tuple[str, ...]]]

# A cleaned row with its long tables, before the repeats are counted.
type CleanedRow = tuple[bool, dict[str, str], Tables]


class TableCleaner(Protocol):
    """Clean, defer and describe the tables of one source."""

    def is_redirect(self, table_name: str) -> bool:
        """Tell whether the table ``table_name`` holds redirects."""

    def deferral(
        self, row: Mapping[str, str], *, redirect: bool
    ) -> tuple[str, tuple[str, ...]]:
        """Return why a whole row is deferred, and the columns."""

    def clean(
        self, row: Mapping[str, str], *, redirect: bool
    ) -> tuple[dict[str, str], Tables, list[DeferredItem]]:
        """Return a cleaned row, its long tables and deferred values."""

    @property
    def counted(self) -> bool:
        """Tell whether the repeats of the source are counted."""

    def count(self, rows: Iterable[CleanedRow]) -> None:
        """Count the repeats among the rows written for the source."""

    def record_hit(
        self, cells: Mapping[str, str], *, redirect: bool
    ) -> tuple[str, tuple[str, ...]]:
        """Return why a cleaned row is deferred, and the columns."""

    def narrow(
        self, tables: Mapping[str, Sequence[tuple[str, ...]]]
    ) -> tuple[Tables, list[DeferredItem]]:
        """Split the long rows of a record into kept and deferred."""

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


class RecordSidecarWriter(Protocol):
    """Write the record sidecar tables of one source."""

    def clean(
        self,
        stack: ExitStack,
        location: tuple[str, Path],
        record: tuple[int, dict[str, str]],
        sampling: tuple[bool, str],
    ) -> dict[str, str]:
        """Resolve references; write the sidecar tables and rows."""

    def apply_metadata(self, summary: dict[str, Any], part: str) -> None:
        """Attach the sidecar tables to the summary of ``part``."""


type SidecarFactory = Callable[
    [TableFiles, ColumnLayout, pl_cleanup_writers.PlCleanup],
    RecordSidecarWriter,
]

RECORD_SIDECARS: SourceRegistry[SidecarFactory] = SourceRegistry(
    "RECORD_SIDECARS"
)


class SideTableMerger(Protocol):
    """Merge the side tables of one source into the raw cells."""

    def __init__(self, path: Path, summary: Mapping[str, Any], /) -> None:
        """Load what the side tables say about this table."""

    @property
    def active(self) -> bool:
        """Whether any side table of the source is present."""

    def merge_into(self, row_num: int, cells: dict[str, str], /) -> None:
        """Restore the cells of the 1-based ``row_num``."""

    @classmethod
    def column_changes(
        cls, summary: Mapping[str, Any], /
    ) -> tuple[Sequence[str], Sequence[str]]:
        """Return the restored and replaced columns of the table."""


SIDE_TABLE_MERGERS: SourceRegistry[type[SideTableMerger]] = SourceRegistry(
    "SIDE_TABLE_MERGERS"
)
