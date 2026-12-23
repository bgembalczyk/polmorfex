"""Lazy per-source registries filled by the ``source_modules`` packages.

The core never names a source. Each source lives in a package
``polmorfex.source_modules.<id>`` that registers what is specific to
it (reader, adapters, table rules, ...) in the registries below. A
registry is a read-only mapping (or set) of source ids: the first read
imports every installed source package, so a source whose package is
absent (a disabled one kept on its own branch) is simply not there.
"""

from collections.abc import Iterable, Iterator, Mapping, MutableMapping
from collections.abc import Set as AbstractSet
from importlib import import_module
from typing import Final, override

SOURCE_MODULES_PACKAGE: Final = "polmorfex.source_modules"
_STATE = {"loading": False, "loaded": False}


def ensure_loaded() -> None:
    """Import every installed source package exactly once.

    Reads made while the packages are still being imported see the
    entries registered so far and do not start a second import.
    """
    if _STATE["loaded"] or _STATE["loading"]:
        return
    _STATE["loading"] = True
    try:
        import_module(SOURCE_MODULES_PACKAGE)
    finally:
        _STATE["loading"] = False
    _STATE["loaded"] = True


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
