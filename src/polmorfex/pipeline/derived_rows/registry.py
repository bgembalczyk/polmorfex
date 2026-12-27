"""Registry of the derived-row families of each source."""

from typing import TYPE_CHECKING

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from polmorfex.pipeline.derived_rows.dataclasses import DerivedRowsSpec

DERIVED_ROWS: SourceRegistry[DerivedRowsSpec] = SourceRegistry("DERIVED_ROWS")

__all__ = ["DERIVED_ROWS"]
