"""Manifest loading, downloading, and hash verification for sources."""

import hashlib
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, cast

import yaml

if TYPE_CHECKING:
    from pathlib import Path

StorageMode = Literal["git", "external"]

_CHUNK_SIZE = 1024 * 1024
_TIMEOUT_SECONDS = 60
_ALLOWED_SCHEMES = frozenset({"http", "https"})
_SHA256_RE = re.compile(r"[0-9a-f]{64}")


class SourceError(RuntimeError):
    """Raised when a source manifest or data file fails validation."""


@dataclass(frozen=True, slots=True)
class SourceFile:
    """Single file entry declared in a ``SOURCE.yaml`` manifest."""

    path: str
    sha256: str
    storage: StorageMode = "git"
    url: str | None = None
    expected_bytes: int | None = None


@dataclass(frozen=True, slots=True)
class SourceManifest:
    """Parsed provenance manifest for one external data source."""

    source_id: str
    name: str
    directory: Path
    files: tuple[SourceFile, ...]


def _require_str(mapping: dict[object, object], key: str, ctx: str) -> str:
    value = mapping.get(key)
    if not isinstance(value, str) or not value.strip():
        msg = f"Missing or invalid string field '{key}' in {ctx}"
        raise SourceError(msg)
    return value


def _parse_file_entry(raw: object, ctx: str) -> SourceFile:
    if not isinstance(raw, dict):
        msg = f"File entry in {ctx} must be a mapping"
        raise SourceError(msg)
    entry = cast("dict[object, object]", raw)
    path = _require_str(entry, "path", ctx)
    sha256 = _require_str(entry, "sha256", ctx).lower()
    if not _SHA256_RE.fullmatch(sha256):
        msg = f"Invalid 'sha256' for '{path}' in {ctx}"
        raise SourceError(msg)

    raw_storage = entry.get("storage", "git")
    if raw_storage not in ("git", "external"):
        msg = f"Unsupported storage '{raw_storage}' for '{path}' in {ctx}"
        raise SourceError(msg)
    storage: StorageMode = raw_storage

    raw_url = entry.get("url")
    url: str | None = None
    if raw_url is not None:
        if not isinstance(raw_url, str) or not raw_url.strip():
            msg = f"Invalid 'url' for '{path}' in {ctx}"
            raise SourceError(msg)
        url = raw_url

    if storage == "external" and url is None:
        msg = f"External file '{path}' in {ctx} requires a 'url'"
        raise SourceError(msg)

    raw_bytes = entry.get("bytes")
    expected_bytes: int | None = None
    if raw_bytes is not None:
        if isinstance(raw_bytes, bool) or not isinstance(raw_bytes, int):
            msg = f"Invalid 'bytes' for '{path}' in {ctx}"
            raise SourceError(msg)
        expected_bytes = raw_bytes

    return SourceFile(
        path=path,
        sha256=sha256,
        storage=storage,
        url=url,
        expected_bytes=expected_bytes,
    )


def load_manifest(manifest_path: Path) -> SourceManifest:
    """Load and validate a single ``SOURCE.yaml`` manifest."""
    ctx = str(manifest_path)
    try:
        raw = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        msg = f"Cannot read manifest {ctx}: {exc}"
        raise SourceError(msg) from exc
    if not isinstance(raw, dict):
        msg = f"Manifest {ctx} must contain a top-level mapping"
        raise SourceError(msg)
    data = cast("dict[object, object]", raw)

    source_id = _require_str(data, "id", ctx)
    if source_id != manifest_path.parent.name:
        msg = f"Manifest {ctx}: 'id' must equal its directory name"
        raise SourceError(msg)
    name = _require_str(data, "name", ctx)
    raw_files = data.get("files")
    if not isinstance(raw_files, list) or not raw_files:
        msg = f"Manifest {ctx} must declare a non-empty 'files' list"
        raise SourceError(msg)

    files = tuple(_parse_file_entry(item, ctx) for item in raw_files)
    return SourceManifest(
        source_id=source_id,
        name=name,
        directory=manifest_path.parent,
        files=files,
    )


def discover_manifests(sources_dir: Path) -> list[SourceManifest]:
    """Discover and parse all ``SOURCE.yaml`` manifests."""
    paths = sorted(sources_dir.glob("*/SOURCE.yaml"))
    if not paths:
        msg = f"No SOURCE.yaml manifests found in {sources_dir}"
        raise SourceError(msg)
    return [load_manifest(path) for path in paths]


def resolve_file_path(
    manifest: SourceManifest,
    item: SourceFile,
    downloads_dir: Path,
) -> Path:
    """Return the local filesystem path for a declared source file."""
    base = (
        downloads_dir / manifest.source_id
        if item.storage == "external"
        else manifest.directory
    )
    resolved_base = base.resolve()
    candidate = (base / item.path).resolve()
    if not candidate.is_relative_to(resolved_base):
        msg = f"Path '{item.path}' escapes source directory '{base}'"
        raise SourceError(msg)
    return candidate


def compute_sha256(file_path: Path) -> str:
    """Compute the lowercase hex SHA-256 digest of ``file_path``."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while chunk := handle.read(_CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()


def _validate_url(url: str) -> None:
    scheme = urllib.parse.urlsplit(url).scheme.lower()
    if scheme not in _ALLOWED_SCHEMES:
        msg = f"Unsupported URL scheme '{scheme}' in '{url}'"
        raise SourceError(msg)


def download_file(url: str, destination: Path) -> None:
    """Download ``url`` to ``destination``.

    Not atomic: callers pass a temporary path and rename it after
    verification.
    """
    _validate_url(url)
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with (
            urllib.request.urlopen(  # noqa: S310
                url,
                timeout=_TIMEOUT_SECONDS,
            ) as response,
            destination.open("wb") as output,
        ):
            while chunk := response.read(_CHUNK_SIZE):
                output.write(chunk)
    except OSError as exc:
        msg = f"Download failed for '{url}': {exc}"
        raise SourceError(msg) from exc


def _fetch_verified(url: str, target: Path, item: SourceFile) -> None:
    part_path = target.with_name(f"{target.name}.part")
    try:
        download_file(url, part_path)
        _verify_file(part_path, item)
        part_path.replace(target)
    finally:
        part_path.unlink(missing_ok=True)


def _verify_file(file_path: Path, item: SourceFile) -> None:
    if not file_path.is_file():
        msg = f"Missing source file: {file_path}"
        raise SourceError(msg)
    if item.expected_bytes is not None:
        actual_bytes = file_path.stat().st_size
        if actual_bytes != item.expected_bytes:
            msg = (
                f"Size mismatch for {file_path}: "
                f"expected {item.expected_bytes}, got {actual_bytes}"
            )
            raise SourceError(msg)
    actual_sha = compute_sha256(file_path)
    if actual_sha != item.sha256:
        msg = (
            f"SHA-256 mismatch for {file_path}: "
            f"expected {item.sha256}, got {actual_sha}"
        )
        raise SourceError(msg)


def sync_sources(
    sources_dir: Path,
    downloads_dir: Path,
    *,
    source_ids: set[str] | None = None,
    verify_only: bool = False,
) -> list[str]:
    """Download external sources unless ``verify_only`` and verify."""
    manifests = discover_manifests(sources_dir)
    if source_ids is not None:
        known = {manifest.source_id for manifest in manifests}
        unknown = sorted(source_ids - known)
        if unknown:
            msg = f"Unknown source ID(s): {', '.join(unknown)}"
            raise SourceError(msg)
        manifests = [
            manifest
            for manifest in manifests
            if manifest.source_id in source_ids
        ]

    report: list[str] = []
    for manifest in manifests:
        for item in manifest.files:
            target = resolve_file_path(manifest, item, downloads_dir)
            if item.storage == "external" and not verify_only:
                if target.is_file() and compute_sha256(target) == item.sha256:
                    _verify_file(target, item)
                    report.append(
                        f"ok (cached): {manifest.source_id}/{item.path}"
                    )
                    continue
                if item.url is None:
                    msg = (
                        f"External file {manifest.source_id}/{item.path} "
                        "has no URL"
                    )
                    raise SourceError(msg)
                _fetch_verified(item.url, target, item)
                report.append(f"downloaded: {manifest.source_id}/{item.path}")
            else:
                _verify_file(target, item)
                report.append(f"ok: {manifest.source_id}/{item.path}")
    return report
