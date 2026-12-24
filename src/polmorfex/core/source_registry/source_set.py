"""The read-only set of source ids filled by source packages."""

from collections.abc import Iterable, Iterator
from collections.abc import Set as AbstractSet
from typing import override

from polmorfex.core.source_registry.functions import ensure_loaded


class SourceSet(AbstractSet[str]):
    """Read-only set of source ids filled by source packages."""

    def __init__(
        self, name: str, initial: AbstractSet[str] | None = None
    ) -> None:
        """Start with the ids declared next to the set."""
        self.name = name
        self._items: set[str] = set(initial or ())

    def register(self, source_id: str) -> None:
        """Add one source id."""
        self._items.add(source_id)

    @override
    def __contains__(self, item: object) -> bool:
        """Return whether ``item`` is in the set."""
        ensure_loaded()
        return item in self._items

    @override
    def __iter__(self) -> Iterator[str]:
        """Iterate over the ids in a stable order."""
        ensure_loaded()
        return iter(sorted(self._items))

    @override
    def __len__(self) -> int:
        """Return the number of ids."""
        ensure_loaded()
        return len(self._items)

    @classmethod
    @override
    def _from_iterable[S](cls, it: Iterable[S]) -> AbstractSet[S]:
        """Return plain frozensets from set operations."""
        return frozenset(it)


__all__ = ["SourceSet"]
