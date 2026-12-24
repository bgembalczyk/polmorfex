"""The mapping ``source id -> T`` filled by source modules."""

from typing import TYPE_CHECKING, overload

from polmorfex.core.source_registry.functions import ensure_loaded

if TYPE_CHECKING:
    from collections.abc import (
        ItemsView,
        Iterator,
        KeysView,
        Mapping,
        ValuesView,
    )


class SourceRegistry[T]:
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

    def __getitem__(self, key: str) -> T:
        """Return the entry of ``key``."""
        if key in self._items:
            return self._items[key]
        ensure_loaded()
        return self._items[key]

    def __contains__(self, key: object) -> bool:
        """Return whether ``key`` has an entry."""
        if key not in self._items:
            ensure_loaded()
        return key in self._items

    def __iter__(self) -> Iterator[str]:
        """Iterate over the registered source ids."""
        ensure_loaded()
        return iter(self._items)

    @overload
    def get(self, key: str) -> T | None: ...
    @overload
    def get[D](self, key: str, default: D) -> T | D: ...
    def get(self, key: str, default: object = None) -> object:
        """Return the entry of ``key``, or ``default``."""
        if key in self:
            return self[key]
        return default

    def keys(self) -> KeysView[str]:
        """Return the registered source ids."""
        ensure_loaded()
        return self._items.keys()

    def values(self) -> ValuesView[T]:
        """Return the entries."""
        ensure_loaded()
        return self._items.values()

    def items(self) -> ItemsView[str, T]:
        """Return the source ids with their entries."""
        ensure_loaded()
        return self._items.items()


__all__ = ["SourceRegistry"]
