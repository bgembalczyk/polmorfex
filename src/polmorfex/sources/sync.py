"""Synchronizing declared source files with local copies."""

import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

from polmorfex.sources.dataclasses import SyncResult
from polmorfex.sources.download import (
    compute_sha256,
    fetch_verified,
    is_valid,
    latest_sha1,
    verify_file,
)
from polmorfex.sources.enums import SyncStatus
from polmorfex.sources.local_fetchers import local_fetcher_for
from polmorfex.sources.manifest import discover_manifests
from polmorfex.sources.manifest_update import (
    count_and_validate_jsonl,
    update_manifest_file_entry,
    validate_ratchet,
)
from polmorfex.sources.source_error import SourceError

if TYPE_CHECKING:
    from collections.abc import Iterator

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


def _sync_local_file(
    manifest: SourceManifest,
    item: SourceFile,
    downloads_dir: Path,
    checksum: tuple[str, str],
    *,
    allow_shrink: bool,
) -> SyncStatus:
    """Fetch or build a ``storage: local`` file with ratchet."""
    algorithm, digest = checksum
    target = manifest.resolve_file(item, downloads_dir)
    fetcher = local_fetcher_for(manifest.source_id, item.path)
    if is_valid(target, item, algorithm, digest):
        return SyncStatus.CACHED if fetcher is not None else SyncStatus.OK
    if fetcher is None:
        return (
            SyncStatus.LOCAL_MISSING
            if not target.exists()
            else SyncStatus.LOCAL_MISMATCH
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
        part_path = Path(temporary) / target.name
        fetcher.build(manifest, item, downloads_dir, part_path)
        if not fetcher.ratchet:
            verify_file(part_path, item, algorithm, digest)
            part_path.replace(target)
            return SyncStatus.DOWNLOADED
        actual_rows = count_and_validate_jsonl(part_path, item.columns)
        validate_ratchet(
            source_id=manifest.source_id,
            item_path=item.path,
            actual_rows=actual_rows,
            expected_rows=item.expected_rows,
            allow_shrink=allow_shrink,
        )
        matched = is_valid(part_path, item, algorithm, digest)
        actual_sha256 = compute_sha256(part_path)
        actual_bytes = part_path.stat().st_size
        part_path.replace(target)
    if matched:
        return SyncStatus.DOWNLOADED
    update_manifest_file_entry(
        manifest.directory / "SOURCE.yaml",
        item.path,
        sha256=actual_sha256,
        size_bytes=actual_bytes,
        rows=actual_rows,
    )
    return SyncStatus.UPDATED


def sync_file(
    manifest: SourceManifest,
    item: SourceFile,
    downloads_dir: Path,
    *,
    verify_only: bool,
    allow_shrink: bool = False,
) -> SyncStatus:
    """Verify one file, downloading it first when allowed and needed."""
    target = manifest.resolve_file(item, downloads_dir)
    algorithm = "sha256"
    digest = item.sha256
    if item.sha1sums_url is not None and item.url is not None:
        algorithm = "sha1"
        digest = latest_sha1(item.sha1sums_url, item.url)
    if digest is None:
        msg = f"Missing checksum for {manifest.source_id}/{item.path}"
        raise SourceError(msg)
    if item.storage == "local" and not verify_only:
        return _sync_local_file(
            manifest,
            item,
            downloads_dir,
            (algorithm, digest),
            allow_shrink=allow_shrink,
        )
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
