"""Synchronizing declared source files with local copies."""

from typing import TYPE_CHECKING

from polmorfex.sources.dataclasses import SyncResult
from polmorfex.sources.manifest import discover_manifests
from polmorfex.sources.source_error import SourceError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.sources.enums import SyncStatus
    from polmorfex.sources.source_file import SourceFile
    from polmorfex.sources.source_manifest import SourceManifest


def select_manifests(
    manifests: list[SourceManifest],
    source_ids: set[str] | None,
) -> list[SourceManifest]:
    """Keep the requested manifests; ``None`` keeps all of them."""
    if source_ids is None:
        return manifests
    unknown = sorted(source_ids - {m.source_id for m in manifests})
    if unknown:
        msg = f"Unknown source ID(s): {', '.join(unknown)}"
        raise SourceError(msg)
    return [m for m in manifests if m.source_id in source_ids]


def sync_file(
    manifest: SourceManifest,
    item: SourceFile,
    downloads_dir: Path,
    *,
    verify_only: bool,
    allow_shrink: bool = False,
) -> SyncStatus:
    """Verify one file, downloading it first when allowed and needed."""
    return manifest.sync_file(
        item,
        downloads_dir,
        verify_only=verify_only,
        allow_shrink=allow_shrink,
    )


def sync_sources(
    sources_dir: Path,
    downloads_dir: Path,
    *,
    source_ids: set[str] | None = None,
    verify_only: bool = False,
    allow_shrink: bool = False,
) -> Iterator[SyncResult]:
    """Sync declared files one by one, yielding each result."""
    manifests = select_manifests(discover_manifests(sources_dir), source_ids)
    for manifest in manifests:
        for item in manifest.files:
            status = sync_file(
                manifest,
                item,
                downloads_dir,
                verify_only=verify_only,
                allow_shrink=allow_shrink,
            )
            yield SyncResult(manifest.source_id, item.path, status)
