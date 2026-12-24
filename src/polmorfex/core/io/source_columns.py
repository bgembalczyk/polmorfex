"""The ``SourceColumns`` dataclass."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, NamedTuple, Self

from polmorfex.core.source_flags import ALL_SOURCES

if TYPE_CHECKING:
    from collections.abc import Sequence


class SourceFlagColumn(NamedTuple):
    """One flag column: its header index and the source bit."""

    column_index: int
    bit: int


@dataclass(frozen=True, slots=True)
class SourceColumns:
    """The source columns of a stage table header."""

    csv_indices: tuple[int, ...]
    flags: tuple[SourceFlagColumn, ...]

    @classmethod
    def of(cls, columns: Sequence[str]) -> Self:
        """Return the source columns of the table header ``columns``."""
        return cls(
            csv_indices=tuple(
                i
                for i, col in enumerate(columns)
                if col == "sources" or col.endswith("_sources")
            ),
            flags=tuple(
                SourceFlagColumn(columns.index(source.column), int(source))
                for source in ALL_SOURCES
                if source.column in columns
            ),
        )
