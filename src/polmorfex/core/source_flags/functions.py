"""Functions over the source registry and the source selection."""

import warnings
from typing import TYPE_CHECKING

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    PUBLIC_LICENSES,
    SPECS_BY_ID,
)
from polmorfex.sources import (
    SourceError,
    SourceManifest,
    discover_manifests,
    select_manifests,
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


def select_sources(
    sources_dir: Path,
    source_ids: Iterable[str] | None = None,
) -> list[SourceManifest]:
    """Choose the sources to run.

    ``None`` chooses every declared source except those in
    ``DISABLED_BY_DEFAULT``; an explicit selection may name them.

    The one selection every stage and ``fetch``/``verify`` use. It
    refuses unknown ids and sources without a registry entry.
    """
    manifests = select_manifests(
        discover_manifests(sources_dir),
        None if source_ids is None else set(source_ids),
    )
    if source_ids is None:
        manifests = [
            manifest
            for manifest in manifests
            if manifest.source_id not in DISABLED_BY_DEFAULT
        ]
        # A manifest whose source package is not installed is skipped.
        for manifest in manifests:
            if manifest.source_id not in SPECS_BY_ID:
                warnings.warn(
                    f"Skipping {manifest.source_id}: no source package",
                    stacklevel=2,
                )
        manifests = [m for m in manifests if m.source_id in SPECS_BY_ID]
    require_supported(manifest.source_id for manifest in manifests)
    return manifests
