"""Manifest loading, downloading, and hash verification for sources."""

from polmorfex.sources.constants import (
    ALLOWED_SCHEMES,
    CHUNK_SIZE,
    SHA256_RE,
    TIMEOUT_SECONDS,
    USER_AGENT,
)
from polmorfex.sources.dataclasses import SyncResult
from polmorfex.sources.download import (
    compute_digest,
    compute_sha256,
    download_file,
    fetch_verified,
    is_valid,
    latest_sha1,
    source_request,
    verify_file,
)
from polmorfex.sources.enums import SyncStatus
from polmorfex.sources.manifest import (
    discover_manifests,
    find_manifest,
    is_reference_file,
    load_manifest,
    parse_checksums,
    parse_file_entry,
    raw_source_path,
    require_str,
    resolve_file_path,
)
from polmorfex.sources.source_error import SourceError
from polmorfex.sources.source_file import SourceFile
from polmorfex.sources.source_manifest import SourceManifest
from polmorfex.sources.sync import select_manifests, sync_file, sync_sources
from polmorfex.sources.types import StorageMode

__all__ = [
    "ALLOWED_SCHEMES",
    "CHUNK_SIZE",
    "SHA256_RE",
    "TIMEOUT_SECONDS",
    "USER_AGENT",
    "SourceError",
    "SourceFile",
    "SourceManifest",
    "StorageMode",
    "SyncResult",
    "SyncStatus",
    "compute_digest",
    "compute_sha256",
    "discover_manifests",
    "download_file",
    "fetch_verified",
    "find_manifest",
    "is_reference_file",
    "is_valid",
    "latest_sha1",
    "load_manifest",
    "parse_checksums",
    "parse_file_entry",
    "raw_source_path",
    "require_str",
    "resolve_file_path",
    "select_manifests",
    "source_request",
    "sync_file",
    "sync_sources",
    "verify_file",
]
