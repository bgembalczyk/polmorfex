"""Validation and construction helpers for the source registry."""

from polmorfex.core.source_flags import SOURCES, SPECS_BY_ID
from polmorfex.pipeline.lifted_tables import LIFTS
from polmorfex.pipeline.normalized_words import ADAPTERS
from polmorfex.pipeline.raw_sources import HEADERLESS
from polmorfex.pipeline.singleton_lists import (
    SINGLETON_LISTS,
    UNWRAPPED_OBJECTS,
)
from polmorfex.pipeline.source_registry.dataclasses import SourceBinding
from polmorfex.pipeline.word_extraction import SOURCE_READERS
from polmorfex.readers import READERS_BY_ID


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
