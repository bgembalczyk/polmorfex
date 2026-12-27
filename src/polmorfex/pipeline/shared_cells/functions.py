"""Lookups and column-name helpers of the shared cells."""

from itertools import chain
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.shared_cells.constants import SHARED_CELLS_KEY
from polmorfex.pipeline.shared_cells.registry import SHARED_CELLS

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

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


def unfold_names(
    columns: Sequence[str], summary: Mapping[str, Any]
) -> list[str]:
    """Put the shared columns in the place of their key."""
    meta = summary.get(SHARED_CELLS_KEY)
    if meta is None:
        return list(columns)
    return list(
        chain.from_iterable(
            meta["value_columns"] if name == meta["key_column"] else (name,)
            for name in columns
        )
    )
