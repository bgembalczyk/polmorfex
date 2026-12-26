"""Per-source hooks of the ``word_extraction`` stage.

A source package registers here the mergers that rebuild the cells
of its companion tables while the rows of a Stage 00b table are read.
"""

from typing import TYPE_CHECKING, Protocol

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path
    from typing import Any


class RowMerger(Protocol):
    """Rebuild the companion columns of one row of a table."""

    def __init__(self, path: Path, summary: Mapping[str, Any], /) -> None:
        """Load what the companion tables say about this table."""

    @property
    def active(self) -> bool:
        """Whether any companion table of the source is present."""

    @classmethod
    def native_columns(cls, summary: Mapping[str, Any], /) -> list[str] | None:
        """Return the native columns, or ``None`` for other tables."""

    def number_into(self, position: int, cells: dict[str, str], /) -> None:
        """Set the columns numbered before the other restorers run."""

    def merge_into(self, position: int, cells: dict[str, str], /) -> None:
        """Rebuild the companion cells of 1-based ``position``."""


ROW_RESTORES: SourceRegistry[tuple[type[RowMerger], ...]] = SourceRegistry(
    "ROW_RESTORES"
)
