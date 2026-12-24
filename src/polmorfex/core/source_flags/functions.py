"""Functions converting source bit masks to and from text."""

import warnings
from functools import cache
from typing import TYPE_CHECKING

from polmorfex.core.source_flags.constants import (
    ALL_SOURCES,
    DISABLED_BY_DEFAULT,
    FULL_NAMES,
    MASK_BY_NAME,
    PUBLIC_LICENSES,
    SHORT_NAMES,
    SOURCES,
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

    from polmorfex.core.source_flags.enums import Capability, SourceFlag
    from polmorfex.core.source_flags.source_spec import SourceSpec
    from polmorfex.sources import SourceManifest


def source_names(mask: int) -> list[str]:
    """Return ids of the sources set in ``mask``, in the bit order."""
    return [source.source_id for source in ALL_SOURCES if mask & source]


def format_sources(mask: int) -> str:
    """Format ``mask`` as the value of a ``sources`` column."""
    return FULL_NAMES[mask]


def format_short_sources(mask: int) -> str:
    """Format ``mask`` with short names and ``-`` for none."""
    return SHORT_NAMES[mask]


def flag_columns(sources: tuple[SourceFlag, ...]) -> list[str]:
    """Return the 0/1 column names followed by ``source_count``."""
    return [*(source.column for source in sources), "source_count"]


@cache
def format_flags(mask: int, sources: tuple[SourceFlag, ...]) -> str:
    """Return the values matching :func:`flag_columns`."""
    bits = "\t".join("1" if mask & source else "0" for source in sources)
    return f"{bits}\t{mask.bit_count()}"


def mask_from_flags(
    cells: Iterable[str],
    sources: tuple[SourceFlag, ...],
) -> int:
    """Pack ``0``/``1`` source flag cells matching ``sources``."""
    mask = 0
    for source, cell in zip(sources, cells, strict=True):
        if cell == "1":
            mask |= source
    return mask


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
    if manifest.license_spdx in PUBLIC_LICENSES:
        return manifest
    return None


def public_source_mask(sources_dir: Path) -> int:
    """Read which pipeline sources declare an accepted open license."""
    mask = 0
    for source in ALL_SOURCES:
        path = sources_dir / "lexical" / source.source_id / "SOURCE.yaml"
        if path.is_file() and load_public_manifest(path) is not None:
            mask |= source
    return mask


def public_source_ids(sources_dir: Path) -> frozenset[str]:
    """Return the ids of the sources whose values may be committed."""
    found: set[str] = set()
    for path in sources_dir.glob("*/*/SOURCE.yaml"):
        manifest = load_public_manifest(path)
        if manifest is not None:
            found.add(manifest.source_id)
    return frozenset(
        source_id
        for source_id in found
        if source_id not in SPECS_BY_ID or SPECS_BY_ID[source_id].sampled
    )


@cache
def sources_with(capability: Capability) -> frozenset[str]:
    """Return the ids of the sources that have ``capability``."""
    return frozenset(
        spec.source_id for spec in SOURCES if capability in spec.capabilities
    )


def spec_of(source_id: str) -> SourceSpec:
    """Return the registry entry of ``source_id``."""
    try:
        return SPECS_BY_ID[source_id]
    except KeyError as exc:
        msg = f"Unsupported source '{source_id}': not in the registry"
        raise SourceError(msg) from exc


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
