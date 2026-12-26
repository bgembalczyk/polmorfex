"""Per-source hooks of the ``source_words`` stage.

A source package implements here the encoders that turn the rows of a
Stage 00b table into the rows of the companion tables of the source.
"""

from typing import TYPE_CHECKING, Protocol

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping
    from contextlib import ExitStack
    from pathlib import Path
    from typing import Any, ClassVar

    from polmorfex.pipeline.listed_deferral import Hit
    from polmorfex.pipeline.source_words.raw_source import RawSource
    from polmorfex.pipeline.source_words.reshape import Reshape
    from polmorfex.pipeline.source_words.source_row import SourceRow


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

    def written(self, row: Mapping[str, str]) -> tuple[dict[str, str], Hit]:
        """Return the cells the listed conditions see, and a fault."""

    def prepare_listed(
        self, rows: Iterable[Mapping[str, str]], /, *, listed: bool
    ) -> None:
        """Learn the counted rows and whether the lists apply."""

    def set_aside(self, row: Mapping[str, str]) -> None:
        """Record that ``row`` went to the deferred table."""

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


class RowIterator(Protocol):
    """Iterate the rows of one source table with their contexts."""

    def __call__(
        self,
        raw: RawSource,
        table: str,
        files: list[str],
        reshaped: Reshape,
    ) -> Iterator[SourceRow]:
        """Yield the source rows of ``table``."""


class DeferralCheck(Protocol):
    """Return the source-specific deferral reason of one row."""

    def __call__(
        self, row: Mapping[str, str], context: object = None, /
    ) -> tuple[str, tuple[str, ...]]:
        """Return ``(reason, columns)`` for ``row``."""


SOURCE_EXPORTS: SourceRegistry[type[SourceExport]] = SourceRegistry(
    "SOURCE_EXPORTS"
)

ROW_ITERATORS: SourceRegistry[RowIterator] = SourceRegistry("ROW_ITERATORS")

DEFERRAL_CHECKS: SourceRegistry[DeferralCheck] = SourceRegistry(
    "DEFERRAL_CHECKS"
)
