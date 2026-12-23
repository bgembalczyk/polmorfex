"""The ``SOURCE_READERS`` registry of the ``word_extraction`` stage."""

from typing import TYPE_CHECKING

from polmorfex.core.source_flags.registry import (
    SourceRegistry,
)

if TYPE_CHECKING:
    from polmorfex.pipeline.types import Extractor

# Register one source at a time; each has its own native word table.
SOURCE_READERS: SourceRegistry[Extractor] = SourceRegistry(
    "SOURCE_READERS",
    {},
)
