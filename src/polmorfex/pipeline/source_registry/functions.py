"""Validation of the source registries."""

from polmorfex.core.source_flags import SPECS_BY_ID
from polmorfex.pipeline.constants import (
    SAMPLE_FIELDS,
    SAMPLE_TOKEN_COLUMNS,
)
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

    A source is installed when its package said where the words of its
    rows are: in ``SAMPLE_FIELDS``, or in ``SAMPLE_TOKEN_COLUMNS`` for
    rows of tokens. The specs, adapters and source readers must name
    exactly those sources, and the other registries only them.
    """
    installed = set(SAMPLE_FIELDS) | set(SAMPLE_TOKEN_COLUMNS)
    missing = sorted(installed - set(SPECS_BY_ID))
    extra = sorted(set(SPECS_BY_ID) - installed)
    if missing or extra:
        msg = (
            "SPECS_BY_ID out of sync with the installed sources: "
            f"missing={missing}, extra={extra}"
        )
        raise ValueError(msg)

    required: tuple[tuple[str, set[str]], ...] = (
        ("ADAPTERS", set(ADAPTERS)),
        ("SOURCE_READERS", set(SOURCE_READERS)),
    )
    for name, keys in required:
        missing = sorted(installed - keys)
        extra = sorted(keys - installed)
        if missing or extra:
            msg = (
                f"Registry {name} out of sync with the installed sources: "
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
        extra = sorted(keys - installed)
        if extra:
            msg = f"Registry {name} references unknown sources: {extra}"
            raise ValueError(msg)
