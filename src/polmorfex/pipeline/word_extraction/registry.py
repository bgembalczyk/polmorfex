"""The registries of the ``word_extraction`` stage."""

from polmorfex.core.source_registry import (
    SourceRegistry,
)

# The order of the files of a source that has more than one.
FILE_ORDER: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "FILE_ORDER",
    {},
)
