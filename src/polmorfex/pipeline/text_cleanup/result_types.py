"""Named result types of the text-cleanup functions."""

from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from polmorfex.pipeline.text_cleanup.text_cleanup_stats import (
        TextCleanupStats,
    )


class PlaceholderCleared(NamedTuple):
    """Row with placeholder cells cleared and the cleared count."""

    row: dict[str, str]
    cleared: int


class CleanedTextRow(NamedTuple):
    """Row after the text cleanup and its cleanup stats."""

    row: dict[str, str]
    stats: TextCleanupStats
