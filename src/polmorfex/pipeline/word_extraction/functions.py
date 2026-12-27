"""Functions of the ``word_extraction`` stage."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from polmorfex.pipeline.lifted_tables.row import Row
    from polmorfex.pipeline.word_extraction.hooks import RowMerger


def merge_companions(
    position: int,
    cells: Row,
    mergers: Sequence[RowMerger],
) -> None:
    """Call ``merge_into`` of every registered row merger."""
    for merger in mergers:
        merger.merge_into(position, cells)
