"""Source packages: everything specific to one source lives here.

``source_modules/<id>/`` holds the reader, the 00b extractor, the 00c
adapter and the table rules of the source with the manifest id ``<id>``
and registers them in the registries of ``polmorfex.core.source_flags``.
Removing a package removes the source; the rest of the code does not
change (see ``agents/wiki`` page "Moduły źródeł").
"""

import pkgutil
from importlib import import_module
from pathlib import Path

_SKIP_PACKAGES = frozenset({"families"})

for _info in sorted(
    pkgutil.iter_modules([str(Path(__file__).parent)]),
    key=lambda info: info.name,
):
    if _info.ispkg and _info.name not in _SKIP_PACKAGES:
        import_module(f"{__name__}.{_info.name}")
