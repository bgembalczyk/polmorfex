"""Runtime registry of source bindings built at import time."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.source_registry.functions import build_source_bindings

if TYPE_CHECKING:
    from polmorfex.core.source_flags import Capability
    from polmorfex.pipeline.source_registry.dataclasses import SourceBinding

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
