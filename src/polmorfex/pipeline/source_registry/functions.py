"""Validation of the source registries."""

from polmorfex.core.source_flags import SPECS_BY_ID
from polmorfex.pipeline.constants import (
    SAMPLE_FIELDS,
    SAMPLE_TOKEN_COLUMNS,
)
from polmorfex.pipeline.lifted_tables import LIFTS
from polmorfex.pipeline.raw_sources import HEADERLESS
from polmorfex.pipeline.singleton_lists import (
    SINGLETON_LISTS,
    UNWRAPPED_OBJECTS,
)


def validate_source_registry() -> None:
    """Verify the registries of the installed source packages agree.

    A source is installed when its package said where the words of its
    rows are: in ``SAMPLE_FIELDS``, or in ``SAMPLE_TOKEN_COLUMNS`` for
    rows of tokens. The other registries must name only those sources;
    the specs may also name a source that keeps a bit in the masks but
    whose package is not installed.
    """
    installed = set(SAMPLE_FIELDS) | set(SAMPLE_TOKEN_COLUMNS)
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
