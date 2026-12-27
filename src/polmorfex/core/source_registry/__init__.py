"""Lazy per-source registries filled by the ``source_modules`` packages.

The core never names a source. Each source lives in a package
``polmorfex.source_modules.<id>`` that registers what is specific to
it (reader, adapters, table rules, ...) in the registries below. A
registry is a read-only mapping (or set) of source ids: the first read
imports every installed source package, so a source whose package is
absent (a disabled one kept on its own branch) is simply not there.
"""

from polmorfex.core.source_registry.constants import (
    SOURCE_MODULES_PACKAGE,
    STATE,
)
from polmorfex.core.source_registry.functions import ensure_loaded
from polmorfex.core.source_registry.source_registry import SourceRegistry
from polmorfex.core.source_registry.source_set import SourceSet

__all__ = [
    "SOURCE_MODULES_PACKAGE",
    "STATE",
    "SourceRegistry",
    "SourceSet",
    "ensure_loaded",
]
