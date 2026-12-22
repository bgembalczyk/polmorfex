"""Unified pipeline-level source bindings and completeness validation.

Connects each source's core capability declaration (``SourceSpec``) with
its reader, Stage 00b extractor, Stage 00c adapter, and optional table
configuration (headerless columns, lifted structures, singleton lists)
without introducing any ``core -> pipeline`` dependency.
"""

from polmorfex.pipeline.source_registry.dataclasses import SourceBinding
from polmorfex.pipeline.source_registry.functions import (
    build_source_bindings,
    validate_source_registry,
)
from polmorfex.pipeline.source_registry.registry import (
    SOURCE_BINDINGS,
    binding_for,
    bindings_with,
)

__all__ = [
    "SOURCE_BINDINGS",
    "SourceBinding",
    "binding_for",
    "bindings_with",
    "build_source_bindings",
    "validate_source_registry",
]
