"""Data classes for unified source bindings."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.core.source_flags import Capability, SourceSpec
    from polmorfex.pipeline.lifted_tables import Lift
    from polmorfex.pipeline.types import Adapter, Extractor
    from polmorfex.readers.base import Reader


@dataclass(frozen=True, slots=True)
class SourceBinding:
    """All pipeline adapters and table rules bound to one source."""

    spec: SourceSpec
    reader: type[Reader]
    extractor: Extractor
    adapter: Adapter
    headerless: tuple[str, ...] | None = None
    lift: Lift | None = None
    singleton_lists: tuple[str, ...] = ()
    unwrapped_objects: tuple[tuple[str, tuple[str, ...]], ...] = ()

    @property
    def source_id(self) -> str:
        """Return the canonical identifier of the bound source."""
        return self.spec.source_id

    def has(self, capability: Capability) -> bool:
        """Return whether the bound source provides ``capability``."""
        return capability in self.spec.capabilities
