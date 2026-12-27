"""Store cells that many rows of a table share once, in another table.

The cells of the shared columns are taken together: each combination
is a row of the shared table, and the rows of the main table have the
number of that row instead, counted from 1. The columns are those of
the written table, after a column was split or its values replaced.

Re-exports the public API of the
:mod:`polmorfex.pipeline.shared_cells` package.
"""

from polmorfex.pipeline.shared_cells.constants import SHARED_CELLS_KEY
from polmorfex.pipeline.shared_cells.functions import (
    fold_names,
    shared_cells_for,
    unfold_names,
)
from polmorfex.pipeline.shared_cells.registry import SHARED_CELLS
from polmorfex.pipeline.shared_cells.shared_cells import SharedCells
from polmorfex.pipeline.shared_cells.shared_cells_reader import (
    SharedCellsReader,
)

__all__ = [
    "SHARED_CELLS",
    "SHARED_CELLS_KEY",
    "SharedCells",
    "SharedCellsReader",
    "fold_names",
    "shared_cells_for",
    "unfold_names",
]
