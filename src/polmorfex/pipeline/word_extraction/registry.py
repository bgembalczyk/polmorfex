"""The registries of the ``word_extraction`` stage."""

from typing import TYPE_CHECKING

from polmorfex.core.source_registry import (
    SourceRegistry,
)

if TYPE_CHECKING:
    from polmorfex.pipeline.word_extraction.types import Extractor

# Register one source at a time; each has its own native word table.
SOURCE_READERS: SourceRegistry[Extractor] = SourceRegistry(
    "SOURCE_READERS",
    {},
)

# The order of the files of a source that has more than one.
FILE_ORDER: SourceRegistry[tuple[str, ...]] = SourceRegistry(
    "FILE_ORDER",
    {},
)
