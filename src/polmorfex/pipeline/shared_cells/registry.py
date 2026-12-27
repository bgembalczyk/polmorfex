"""Static registry of the shared-cells rules of the sources."""

from typing import TYPE_CHECKING

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from polmorfex.pipeline.shared_cells.shared_cells import SharedCells

SHARED_CELLS: SourceRegistry[SharedCells] = SourceRegistry("SHARED_CELLS")
