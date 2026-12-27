"""Functions over the source registry."""

from typing import TYPE_CHECKING

from polmorfex.core.source_flags.constants import (
    PUBLIC_LICENSES,
    SPECS_BY_ID,
)
from polmorfex.sources import (
    SourceError,
    SourceManifest,
)

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path


def public_licenses(source_id: str) -> frozenset[str]:
    """Licenses accepted for ``source_id``.

    ``PUBLIC_LICENSES`` plus the spec's ``extra_licenses``; a source
    without a spec has only ``PUBLIC_LICENSES``.
    """
    spec = SPECS_BY_ID.get(source_id)
    if spec is None:
        return PUBLIC_LICENSES
    return PUBLIC_LICENSES | spec.extra_licenses


def public_source_ids(sources_dir: Path) -> frozenset[str]:
    """Return the ids of the sources whose values may be committed."""
    found: set[str] = set()
    for path in sources_dir.glob("*/*/SOURCE.yaml"):
        licenses = public_licenses(path.parent.name)
        manifest = SourceManifest.load_public(path, licenses)
        if manifest is not None:
            found.add(manifest.source_id)
    return frozenset(found)


def require_supported(source_ids: Iterable[str]) -> None:
    """Raise ``SourceError`` for a source the registry lacks."""
    unsupported = sorted(set(source_ids) - SPECS_BY_ID.keys())
    if unsupported:
        msg = f"Unsupported source(s): {', '.join(unsupported)}"
        raise SourceError(msg)
