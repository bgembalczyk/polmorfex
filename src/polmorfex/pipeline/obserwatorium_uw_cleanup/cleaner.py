"""The :class:`~polmorfex.pipeline.table_cleanup.TableCleaner` of UW."""

from typing import TYPE_CHECKING, Self

from polmorfex.pipeline.obserwatorium_uw_cleanup.constants import (
    UW_JSON_COLUMNS,
    UW_KEY,
    UW_REDIRECTS_PART,
    UW_TABLE_COLUMNS,
)
from polmorfex.pipeline.obserwatorium_uw_cleanup.index import (
    UwIndex,
    uw_index,
)
from polmorfex.pipeline.obserwatorium_uw_cleanup.listed import (
    UwListed,
    uw_listed,
)
from polmorfex.pipeline.obserwatorium_uw_cleanup.merger import uw_metadata
from polmorfex.pipeline.obserwatorium_uw_cleanup.records import (
    uw_columns,
    uw_deferral,
    uw_record_row,
    uw_redirect_row,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence
    from typing import Any

    from polmorfex.pipeline.item_deferral import DeferredItem
    from polmorfex.pipeline.table_cleanup import CleanedRow, Tables


class UwCleaner:
    """Clean the tables of the ``obserwatorium_uw`` source."""

    def __init__(self, index: UwIndex) -> None:
        """Store the index of the headwords of the source."""
        self.index = index
        self.listed: UwListed | None = None

    @classmethod
    def from_records(cls, records: Iterable[Mapping[str, str]]) -> Self:
        """Build the cleaner from the raw records of the source."""
        return cls(uw_index(records))

    def columns(self, part: str, columns: Sequence[str]) -> list[str]:
        """Return the columns of a table after the cleanup."""
        return uw_columns(part, columns)

    def is_redirect(self, table_name: str) -> bool:
        """Tell whether ``table_name`` names the redirects table."""
        return table_name == UW_REDIRECTS_PART

    def deferral(
        self, row: Mapping[str, str], *, redirect: bool
    ) -> tuple[str, tuple[str, ...]]:
        """Return why a whole row is deferred, and the columns."""
        return uw_deferral(row, self.index, redirect=redirect)

    def clean(
        self, row: Mapping[str, str], *, redirect: bool
    ) -> tuple[dict[str, str], Tables, list[DeferredItem]]:
        """Return a cleaned row, its long tables and deferred values."""
        if redirect:
            cells, items = uw_redirect_row(row, self.index)
            return cells, {}, items
        return uw_record_row(row, self.index)

    @property
    def counted(self) -> bool:
        """Tell whether the repeats of the source are counted."""
        return self.listed is not None

    def count(self, rows: Iterable[CleanedRow]) -> None:
        """Count the repeats among the rows written for the source."""
        self.listed = uw_listed(rows)

    def record_hit(
        self, cells: Mapping[str, str], *, redirect: bool
    ) -> tuple[str, tuple[str, ...]]:
        """Return why a cleaned row is deferred, and the columns."""
        if self.listed is None:
            return "", ()
        return self.listed.record_hit(cells, redirect=redirect)

    def narrow(
        self, tables: Mapping[str, Sequence[tuple[str, ...]]]
    ) -> tuple[Tables, list[DeferredItem]]:
        """Split the long rows of a record into kept and deferred."""
        if self.listed is None:
            return {name: list(values) for name, values in tables.items()}, []
        return self.listed.narrow(tables)

    def table_columns(self, name: str) -> tuple[str, ...]:
        """Return the columns of the sidecar table ``name``."""
        return UW_TABLE_COLUMNS[name]

    def apply_metadata(
        self, summary: dict[str, Any], tables: Mapping[str, dict[str, Any]]
    ) -> None:
        """Attach the long tables and how to read them back."""
        columns = summary["columns"]
        summary["json_columns"] = [
            *summary["json_columns"],
            *(
                name
                for name in columns
                if name in UW_JSON_COLUMNS
                and name not in summary["json_columns"]
            ),
        ]
        summary[UW_KEY] = uw_metadata(columns, tables)
