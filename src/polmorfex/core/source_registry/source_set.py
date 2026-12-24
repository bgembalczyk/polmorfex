"""The set of source ids filled by source packages."""

from typing import TYPE_CHECKING

from polmorfex.core.source_registry.functions import ensure_loaded

if TYPE_CHECKING:
    from collections.abc import Set as AbstractSet


class SourceSet:
    """Source ids filled by source packages; asked for membership."""

    def __init__(
        self, name: str, initial: AbstractSet[str] | None = None
    ) -> None:
        """Start with the ids declared next to the set."""
        self.name = name
        self._items: set[str] = set(initial or ())

    def register(self, source_id: str) -> None:
        """Add one source id."""
        self._items.add(source_id)

    def __contains__(self, item: object) -> bool:
        """Return whether ``item`` is in the set."""
        ensure_loaded()
        return item in self._items


__all__ = ["SourceSet"]
