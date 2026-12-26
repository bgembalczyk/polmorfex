"""Registry of the Stage 00c word adapters."""

from typing import TYPE_CHECKING

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from polmorfex.pipeline.normalized_words.types import Adapter

ADAPTERS: SourceRegistry[Adapter] = SourceRegistry(
    "ADAPTERS",
    {},
)
