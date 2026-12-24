"""The mapping ``source id -> T`` filled by source modules."""

from collections.abc import Iterator, Mapping, MutableMapping
from typing import override

from polmorfex.core.source_registry.functions import ensure_loaded


class SourceRegistry[T](MutableMapping[str, T]):
    """Mapping ``source id -> T`` filled by source modules."""

    def __init__(
        self, name: str, initial: Mapping[str, T] | None = None
    ) -> None:
        """Start with the entries declared next to the registry."""
        self.name = name
        self._items: dict[str, T] = dict(initial or {})

    def register(self, source_id: str, value: T) -> None:
        """Add the entry of one source; a second entry is an error."""
        if source_id in self._items:
            msg = f"{self.name}: {source_id!r} is registered twice"
            raise ValueError(msg)
        self._items[source_id] = value

    @override
    def __getitem__(self, key: str) -> T:
        """Return the entry of ``key``."""
        if key in self._items:
            return self._items[key]
        ensure_loaded()
        return self._items[key]

    @override
    def __setitem__(self, key: str, value: T) -> None:
        """Replace the entry of ``key`` (tests swap entries)."""
        self._items[key] = value

    @override
    def __delitem__(self, key: str) -> None:
        """Remove the entry of ``key``."""
        ensure_loaded()
        del self._items[key]

    @override
    def __iter__(self) -> Iterator[str]:
        """Iterate over the registered source ids."""
        ensure_loaded()
        return iter(self._items)

    @override
    def __len__(self) -> int:
        """Return the number of registered sources."""
        ensure_loaded()
        return len(self._items)


__all__ = ["SourceRegistry"]
