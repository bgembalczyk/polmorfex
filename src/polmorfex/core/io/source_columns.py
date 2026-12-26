"""The ``SourceColumns`` dataclass."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Self

if TYPE_CHECKING:
    from collections.abc import Sequence


@dataclass(frozen=True, slots=True)
class SourceColumns:
    """The source columns of a stage table header."""

    csv_indices: tuple[int, ...]

    @classmethod
    def of(cls, columns: Sequence[str]) -> Self:
        """Return the source columns of the table header ``columns``."""
        return cls(
            csv_indices=tuple(
                i
                for i, col in enumerate(columns)
                if col == "sources" or col.endswith("_sources")
            ),
        )
