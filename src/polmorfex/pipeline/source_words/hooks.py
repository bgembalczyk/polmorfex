"""Per-source hooks of the ``source_words`` stage.

A source package implements here the encoders that turn the rows of a
Stage 00b table into the rows of the companion tables of the source.
"""

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Mapping
    from contextlib import ExitStack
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
