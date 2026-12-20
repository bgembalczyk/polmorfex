"""Synchronising declared source files with local copies."""

from typing import TYPE_CHECKING

from polmorfex.sources.dataclasses import (
    SourceFile,
    SourceManifest,
    SyncResult,
)
from polmorfex.sources.download import (
    fetch_verified,
    is_valid,
    latest_sha1,
    verify_file,
)
from polmorfex.sources.enums import SyncStatus
from polmorfex.sources.manifest import discover_manifests, resolve_file_path
from polmorfex.sources.source_error import SourceError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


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
) -> SyncStatus:
    """Verify one file, downloading it first when allowed and needed."""
    target = resolve_file_path(manifest, item, downloads_dir)
    if item.storage == "local" and not verify_only and not target.exists():
        return SyncStatus.LOCAL_MISSING
    algorithm = "sha256"
    digest = item.sha256
    if item.sha1sums_url is not None and item.url is not None:
        algorithm = "sha1"
        digest = latest_sha1(item.sha1sums_url, item.url)
    if digest is None:
        msg = f"Missing checksum for {manifest.source_id}/{item.path}"
        raise SourceError(msg)
    if item.storage != "external" or verify_only:
        verify_file(target, item, algorithm, digest)
        return SyncStatus.OK
    if is_valid(target, item, algorithm, digest):
        return SyncStatus.CACHED
    if item.url is None:
        msg = f"External file {manifest.source_id}/{item.path} has no URL"
        raise SourceError(msg)
    fetch_verified(item.url, target, item, algorithm, digest)
    return SyncStatus.DOWNLOADED


def sync_sources(
    sources_dir: Path,
    downloads_dir: Path,
    *,
    source_ids: set[str] | None = None,
    verify_only: bool = False,
) -> Iterator[SyncResult]:
    """Sync declared files one by one, yielding each result."""
    manifests = select_manifests(discover_manifests(sources_dir), source_ids)
    for manifest in manifests:
        for item in manifest.files:
            status = sync_file(
                manifest, item, downloads_dir, verify_only=verify_only
            )
            yield SyncResult(manifest.source_id, item.path, status)
