"""Functions converting source bit masks to and from text."""

import warnings
from functools import cache
from typing import TYPE_CHECKING

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    FULL_NAMES,
    MASK_BY_NAME,
    PUBLIC_LICENSES,
    SPECS_BY_ID,
)
from polmorfex.sources import (
    SourceError,
    discover_manifests,
    load_manifest,
    select_manifests,
)

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from polmorfex.core.source_flags.enums import Capability
    from polmorfex.sources import SourceManifest


def format_sources(mask: int) -> str:
    """Format ``mask`` as the value of a ``sources`` column."""
    return FULL_NAMES[mask]


def mask_from_csv(sources: str) -> int:
    """Pack a comma-separated source string into a bit mask."""
    mask = 0
    for token in sources.split(","):
        source = MASK_BY_NAME.get(token.strip())
        if source is not None:
            mask |= source
    return mask


def load_public_manifest(path: Path) -> SourceManifest | None:
    """Load the manifest at ``path`` if its license is accepted."""
    manifest = load_manifest(path)
    license_spdx = manifest.license_spdx
    if license_spdx in PUBLIC_LICENSES:
        return manifest
    spec = SPECS_BY_ID.get(manifest.source_id)
    if spec is not None and license_spdx in spec.extra_licenses:
        return manifest
    return None


def public_source_ids(sources_dir: Path) -> frozenset[str]:
    """Return the ids of the sources whose values may be committed."""
    found: set[str] = set()
    for path in sources_dir.glob("*/*/SOURCE.yaml"):
        manifest = load_public_manifest(path)
        if manifest is not None:
            found.add(manifest.source_id)
    return frozenset(found)


@cache
def sources_with(capability: Capability) -> frozenset[str]:
    """Return the ids of the sources that have ``capability``."""
    return frozenset(
        spec.source_id
        for spec in SPECS_BY_ID.values()
        if capability in spec.capabilities
    )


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
