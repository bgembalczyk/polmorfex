"""Completeness validation of the per-source registries.

Importing the package checks that each installed source has every table
it needs, without introducing a ``core -> pipeline`` dependency.
"""

from polmorfex.pipeline.source_registry.functions import (
    validate_source_registry,
)

validate_source_registry()

__all__ = [
    "validate_source_registry",
]
