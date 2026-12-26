"""Per-source hooks of the ``source_words`` stage.

A source package implements here the encoders that turn the rows of a
Stage 00b table into the rows of the companion tables of the source.
"""

from typing import TYPE_CHECKING, Protocol

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from collections.abc import Mapping
    from contextlib import ExitStack
    from pathlib import Path
    from typing import Any, ClassVar


class TableEncoder(Protocol):
    """Encode one table into the companion tables of a source."""

    columns: ClassVar[tuple[str, ...]]
    summary_key: ClassVar[str]

    def write_row(
        self,
        stack: ExitStack,
        row_num: int,
        row: Mapping[str, str],
        *,
        sampled: bool,
        key: str,
    ) -> tuple[str, ...]:
        """Extract one row and stream the companion elements."""

    def summary(self) -> dict[str, Any]:
        """Build the SUMMARY metadata of the encoded tables."""

    def deferred_summary(self) -> dict[str, Any]:
        """Build SUMMARY entries for the deferred elements."""


class SourceExport(Protocol):
    """Export the companion tables and links of one source."""

    def encoder(
        self,
        location: tuple[Path, Path],
        table: str,
        columns: list[str],
        *,
        public: bool,
    ) -> TableEncoder | None:
        """Return the encoder of ``table``, or ``None``."""

    def finish(
        self,
        root: Path,
        tables: dict[str, dict[str, dict[str, Any]]],
        *,
        public: bool,
    ) -> None:
        """Write the tables shared by the whole source."""


SOURCE_EXPORTS: SourceRegistry[type[SourceExport]] = SourceRegistry(
    "SOURCE_EXPORTS"
)
