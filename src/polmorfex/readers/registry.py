"""Registry mapping source ids to ``Reader`` subclasses."""

from typing import TYPE_CHECKING

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from polmorfex.readers.base import Reader

READERS_BY_ID: SourceRegistry[type[Reader]] = SourceRegistry(
    "READERS_BY_ID",
    {},
)


def readers() -> tuple[type[Reader], ...]:
    """Return the reader classes of every installed source."""
    return tuple(READERS_BY_ID.values())
