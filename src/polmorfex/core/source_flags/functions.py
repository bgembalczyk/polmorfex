"""Functions converting source bit masks to and from text."""

from functools import cache
from typing import TYPE_CHECKING

from polmorfex.core.source_flags.constants import (
    ALL_SOURCES,
    FULL_NAMES,
    MASK_BY_NAME,
    NEVER_SAMPLED,
    PUBLIC_LICENSES,
    SHORT_NAMES,
)
from polmorfex.sources import load_manifest

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from polmorfex.core.source_flags.source_flag import SourceFlag
    from polmorfex.sources import SourceManifest


def source_names(mask: int) -> list[str]:
    """Return ids of the sources set in ``mask``, in bit order."""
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


def _load_public_manifest(path: Path) -> SourceManifest | None:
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
        if path.is_file() and _load_public_manifest(path) is not None:
            mask |= source
    return mask


def public_source_ids(sources_dir: Path) -> frozenset[str]:
    """Return the ids of the sources whose values may be committed."""
    found: set[str] = set()
    for path in sources_dir.glob("*/*/SOURCE.yaml"):
        manifest = _load_public_manifest(path)
        if manifest is not None:
            found.add(manifest.source_id)
    return frozenset(found) - NEVER_SAMPLED
