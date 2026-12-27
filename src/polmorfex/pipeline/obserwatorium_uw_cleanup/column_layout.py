"""The column layout of the ``obserwatorium_uw`` source."""

from dataclasses import dataclass
from typing import override

from polmorfex.pipeline.obserwatorium_uw_cleanup.records import uw_columns
from polmorfex.pipeline.source_words.table_writers.column_layout import (
    ColumnLayout,
)


@dataclass(slots=True)
class UwColumnLayout(ColumnLayout):
    """Clean the table columns the way the UW tables need."""

    @override
    def cleaned_columns(self, part: str, columns: list[str]) -> list[str]:
        """Return ``columns`` cleaned for the tables of the source."""
        return uw_columns(part, columns)
