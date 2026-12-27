"""Lookups and column-name helpers of the shared cells."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.shared_cells.registry import SHARED_CELLS

if TYPE_CHECKING:
    from collections.abc import Sequence

    from polmorfex.pipeline.shared_cells.shared_cells import SharedCells


def shared_cells_for(
    source: str, columns: Sequence[str]
) -> SharedCells | None:
    """Return the rule of ``source`` if its columns are present."""
    spec = SHARED_CELLS.get(source)
    if spec is None or not set(spec.columns) <= set(columns):
        return None
    return spec


def fold_names(columns: Sequence[str], spec: SharedCells) -> list[str]:
    """Put the key in the place of the first shared column."""
    return [
        spec.key_column if name == spec.columns[0] else name
        for name in columns
        if name not in spec.columns[1:]
    ]
