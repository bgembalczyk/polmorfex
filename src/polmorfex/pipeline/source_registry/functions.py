"""Validation of the source registries."""

from polmorfex.core.source_flags import SPECS_BY_ID
from polmorfex.pipeline.lifted_tables import LIFTS
from polmorfex.pipeline.normalized_words import ADAPTERS
from polmorfex.pipeline.raw_sources import HEADERLESS
from polmorfex.pipeline.singleton_lists import (
    SINGLETON_LISTS,
    UNWRAPPED_OBJECTS,
)
from polmorfex.pipeline.word_extraction import SOURCE_READERS


def validate_source_registry() -> None:
    """Verify the registries of the installed source packages agree.

    A source is installed when its package registered an adapter. The
    other registries must name exactly those sources; the specs may
    also name a source that keeps a bit in the masks but whose package
    is not installed.
    """
    installed = set(ADAPTERS)
    required: tuple[tuple[str, set[str]], ...] = (
        ("SOURCE_READERS", set(SOURCE_READERS)),
    )
    for name, keys in required:
        missing = sorted(installed - keys)
        extra = sorted(keys - installed)
        if missing or extra:
            msg = (
                f"Registry {name} out of sync with ADAPTERS: "
                f"missing={missing}, extra={extra}"
            )
            raise ValueError(msg)
    known = set(SPECS_BY_ID)
    absent = sorted(installed - known)
    unflagged = sorted(
        source_id
        for source_id in known - installed
        if SPECS_BY_ID[source_id].flag is None
    )
    if absent or unflagged:
        msg = (
            "SPECS_BY_ID out of sync with the installed sources: "
            f"unregistered={absent}, without_package={unflagged}"
        )
        raise ValueError(msg)

    optional: tuple[tuple[str, set[str]], ...] = (
        ("HEADERLESS", set(HEADERLESS)),
        ("LIFTS", set(LIFTS)),
        ("SINGLETON_LISTS", set(SINGLETON_LISTS)),
        ("UNWRAPPED_OBJECTS", set(UNWRAPPED_OBJECTS)),
    )
    for name, keys in optional:
        extra = sorted(keys - installed)
        if extra:
            msg = f"Registry {name} references unknown sources: {extra}"
            raise ValueError(msg)
