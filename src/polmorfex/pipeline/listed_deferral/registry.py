"""The registry of the conditions of the listed sources."""

from typing import TYPE_CHECKING

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from polmorfex.pipeline.listed_deferral.condition import Condition

# The conditions of a source, in the order which gives the reason. A
# table is only tested on the columns it has.
LISTED_CONDITIONS: SourceRegistry[tuple[Condition, ...]] = SourceRegistry(
    "LISTED_CONDITIONS"
)
