"""Unified pipeline-level source bindings and completeness validation.

Connects each source's core capability declaration (``SourceSpec``) with
its reader, Stage 00b extractor, Stage 00c adapter, and optional table
configuration (headerless columns, lifted structures, singleton lists)
without introducing any ``core -> pipeline`` dependency.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from polmorfex.core.source_flags import (
    SOURCES,
    SPECS_BY_ID,
    Capability,
    SourceSpec,
)
from polmorfex.pipeline.lifted_tables import LIFTS, Lift
from polmorfex.pipeline.normalized_words import ADAPTERS
from polmorfex.pipeline.raw_sources import HEADERLESS
from polmorfex.pipeline.singleton_lists import (
    SINGLETON_LISTS,
    UNWRAPPED_OBJECTS,
)
from polmorfex.pipeline.word_extraction import SOURCE_READERS, Extractor
from polmorfex.readers import READERS_BY_ID

if TYPE_CHECKING:
    from polmorfex.pipeline.types import Adapter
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


def validate_source_registry() -> None:
    """Verify every source registry matches ``SPECS_BY_ID``."""
    known = set(SPECS_BY_ID)
    required: tuple[tuple[str, set[str]], ...] = (
        ("READERS_BY_ID", set(READERS_BY_ID)),
        ("SOURCE_READERS", set(SOURCE_READERS)),
        ("ADAPTERS", set(ADAPTERS)),
    )
    for name, keys in required:
        missing = sorted(known - keys)
        extra = sorted(keys - known)
        if missing or extra:
            msg = (
                f"Registry {name} out of sync with SPECS_BY_ID: "
                f"missing={missing}, extra={extra}"
            )
            raise ValueError(msg)

    optional: tuple[tuple[str, set[str]], ...] = (
        ("HEADERLESS", set(HEADERLESS)),
        ("LIFTS", set(LIFTS)),
        ("SINGLETON_LISTS", set(SINGLETON_LISTS)),
        ("UNWRAPPED_OBJECTS", set(UNWRAPPED_OBJECTS)),
    )
    for name, keys in optional:
        extra = sorted(keys - known)
        if extra:
            msg = f"Registry {name} references unknown sources: {extra}"
            raise ValueError(msg)


def build_source_bindings() -> dict[str, SourceBinding]:
    """Build and validate the ``source_id -> SourceBinding`` map."""
    validate_source_registry()
    bindings: dict[str, SourceBinding] = {}
    for spec in SOURCES:
        sid = spec.source_id
        unwrapped = tuple(sorted(UNWRAPPED_OBJECTS.get(sid, {}).items()))
        bindings[sid] = SourceBinding(
            spec=spec,
            reader=READERS_BY_ID[sid],
            extractor=SOURCE_READERS[sid],
            adapter=ADAPTERS[sid],
            headerless=HEADERLESS.get(sid),
            lift=LIFTS.get(sid),
            singleton_lists=SINGLETON_LISTS.get(sid, ()),
            unwrapped_objects=unwrapped,
        )
    return bindings


SOURCE_BINDINGS: dict[str, SourceBinding] = build_source_bindings()


def binding_for(source_id: str) -> SourceBinding:
    """Return the unified ``SourceBinding`` for ``source_id``."""
    try:
        return SOURCE_BINDINGS[source_id]
    except KeyError as exc:
        msg = f"Source {source_id!r} is not registered in SOURCE_BINDINGS"
        raise KeyError(msg) from exc


def bindings_with(capability: Capability) -> tuple[SourceBinding, ...]:
    """Return all source bindings providing ``capability``."""
    return tuple(
        binding
        for binding in SOURCE_BINDINGS.values()
        if binding.has(capability)
    )
