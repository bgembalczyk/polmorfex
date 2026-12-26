"""The source registry and the license constants."""

from typing import TYPE_CHECKING

from polmorfex.core.source_registry import (
    SourceRegistry,
    SourceSet,
)

if TYPE_CHECKING:
    from polmorfex.core.source_flags.source_spec import SourceSpec

# Every source the pipeline can read. A manifest without an entry
# here is refused before any stage runs. The source packages fill
# this registry in their ``registrations`` modules.
SPECS_BY_ID: SourceRegistry[SourceSpec] = SourceRegistry("SPECS_BY_ID", {})

# SPDX IDs of open licenses used by project sources. Non-standard
# licenses are declared by the source modules in their ``SourceSpec``.
PUBLIC_LICENSES = frozenset(
    {
        "BSD-2-Clause",
        "CC0-1.0",
        "CC-BY-4.0",
        "CC-BY-SA-3.0",
        "CC-BY-SA-4.0",
    }
)

# Declared and fetchable, but left out when no allowlist is given
# (``--all-sources``). Naming one in ``--config`` or ``--source`` still
# selects it.
DISABLED_BY_DEFAULT: SourceSet = SourceSet(
    "DISABLED_BY_DEFAULT",
    set(),
)

__all__ = [
    "DISABLED_BY_DEFAULT",
    "PUBLIC_LICENSES",
    "SPECS_BY_ID",
]
