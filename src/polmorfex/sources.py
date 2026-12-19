"""Manifest loading, downloading, and hash verification for sources."""

import hashlib
import re
import shutil
import tempfile
import urllib.parse
import urllib.request
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Literal, cast

import yaml

if TYPE_CHECKING:
    from collections.abc import Iterator

type StorageMode = Literal["git", "external", "local"]

CHUNK_SIZE = 1024 * 1024
TIMEOUT_SECONDS = 60
ALLOWED_SCHEMES = frozenset({"http", "https"})
SHA256_RE = re.compile(r"[0-9a-f]{64}")
USER_AGENT = "polmorfex (https://github.com/bgembalczyk/polmorfex)"


class SourceError(RuntimeError):
    """Raised when a source manifest or data file fails validation."""


@dataclass(frozen=True, slots=True)
class SourceFile:
    """Single file entry declared in a ``SOURCE.yaml`` manifest."""

    path: str
    sha256: str | None
    storage: StorageMode = "git"
    url: str | None = None
    expected_bytes: int | None = None
    sha1sums_url: str | None = None
    # The part of a dataset the file holds, e.g. ``train``.
    split: str = ""


# Licence texts, READMEs and PDF originals are kept next to the
# manifest for people; the data they describe is read from other files.
REFERENCE_STEMS = frozenset(
    {"license", "licence", "copying", "readme", "upstream-readme"}
)


def is_reference_file(declared_path: str) -> bool:
    """Tell whether a declared file is a reference, not a data file."""
    path = Path(declared_path)
    return path.suffix.lower() == ".pdf" or path.stem.lower() in (
        REFERENCE_STEMS
    )


@dataclass(frozen=True, slots=True)
class SourceManifest:
    """Parsed provenance manifest for one external data source."""

    source_id: str
    name: str
    directory: Path
    files: tuple[SourceFile, ...]
    license_spdx: str | None = None


def require_str(mapping: dict[object, object], key: str, ctx: str) -> str:
    """Return the non-empty string ``key`` of ``mapping``."""
    value = mapping.get(key)
    if not isinstance(value, str) or not value.strip():
        msg = f"Missing or invalid string field '{key}' in {ctx}"
        raise SourceError(msg)
    return value


def parse_checksums(
    entry: dict[object, object], path: str, storage: StorageMode, ctx: str
) -> tuple[str | None, str | None]:
    """Parse the checksum fields of a file entry."""
    if "sha1sums_url" in entry:
        sha1sums_url = require_str(entry, "sha1sums_url", ctx)
        if storage != "external" or "sha256" in entry:
            msg = (
                f"'sha1sums_url' for '{path}' in {ctx} requires "
                "external storage and no 'sha256'"
            )
            raise SourceError(msg)
        return None, sha1sums_url

    sha256 = require_str(entry, "sha256", ctx).lower()
    if not SHA256_RE.fullmatch(sha256):
        msg = f"Invalid 'sha256' for '{path}' in {ctx}"
        raise SourceError(msg)
    return sha256, None


def parse_file_entry(raw: object, ctx: str) -> SourceFile:
    """Parse one file entry of a source manifest."""
    if not isinstance(raw, dict):
        msg = f"File entry in {ctx} must be a mapping"
        raise SourceError(msg)
    entry = cast("dict[object, object]", raw)
    path = require_str(entry, "path", ctx)
    raw_storage = entry.get("storage", "git")
    if raw_storage not in ("git", "external", "local"):
        msg = f"Unsupported storage '{raw_storage}' for '{path}' in {ctx}"
        raise SourceError(msg)
    storage: StorageMode = raw_storage

    sha256, sha1sums_url = parse_checksums(entry, path, storage, ctx)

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

    raw_split = entry.get("split", "")
    if not isinstance(raw_split, str):
        msg = f"Invalid 'split' for '{path}' in {ctx}"
        raise SourceError(msg)

    return SourceFile(
        path=path,
        sha256=sha256,
        storage=storage,
        url=url,
        expected_bytes=expected_bytes,
        sha1sums_url=sha1sums_url,
        split=raw_split,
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

    source_id = require_str(data, "id", ctx)
    if source_id != manifest_path.parent.name:
        msg = f"Manifest {ctx}: 'id' must equal its directory name"
        raise SourceError(msg)
    name = require_str(data, "name", ctx)
    raw_files = data.get("files")
    if not isinstance(raw_files, list) or not raw_files:
        msg = f"Manifest {ctx} must declare a non-empty 'files' list"
        raise SourceError(msg)

    files = tuple(parse_file_entry(item, ctx) for item in raw_files)
    license_info = data.get("license")
    spdx = license_info.get("spdx") if isinstance(license_info, dict) else None
    return SourceManifest(
        source_id=source_id,
        name=name,
        directory=manifest_path.parent,
        files=files,
        license_spdx=spdx if isinstance(spdx, str) else None,
    )


def discover_manifests(sources_dir: Path) -> list[SourceManifest]:
    """Discover and parse all ``SOURCE.yaml`` manifests.

    Sources live in ``<sources_dir>/<group>/<id>/``.
    """
    paths = sorted(sources_dir.glob("*/*/SOURCE.yaml"))
    if not paths:
        msg = f"No SOURCE.yaml manifests found in {sources_dir}"
        raise SourceError(msg)
    return [load_manifest(path) for path in paths]


def find_manifest(sources_dir: Path, source_id: str) -> SourceManifest:
    """Load the manifest of ``source_id``, whatever its group."""
    paths = sorted(sources_dir.glob(f"*/{source_id}/SOURCE.yaml"))
    if len(paths) != 1:
        msg = (
            f"Expected one SOURCE.yaml for '{source_id}' in {sources_dir}, "
            f"found {len(paths)}"
        )
        raise SourceError(msg)
    return load_manifest(paths[0])


def resolve_file_path(
    manifest: SourceManifest,
    item: SourceFile,
    downloads_dir: Path,
) -> Path:
    """Return the local filesystem path for a declared source file."""
    base = (
        downloads_dir / manifest.directory.parent.name / manifest.source_id
        if item.storage != "git"
        else manifest.directory
    )
    resolved_base = base.resolve()
    candidate = (base / item.path).resolve()
    if not candidate.is_relative_to(resolved_base):
        msg = f"Path '{item.path}' escapes source directory '{base}'"
        raise SourceError(msg)
    return candidate


def raw_source_path(path: Path) -> Path:
    """Use a locally unpacked dictionary if its archive is absent."""
    if not path.is_file() and path.name.endswith((".tab.gz", ".jsonl.gz")):
        return path.with_suffix("")
    return path


def compute_sha256(file_path: Path) -> str:
    """Compute the lowercase hex SHA-256 digest of ``file_path``."""
    return compute_digest(file_path, "sha256")


def compute_digest(file_path: Path, algorithm: str) -> str:
    """Return the hex digest of ``file_path``."""
    with file_path.open("rb") as handle:
        return hashlib.file_digest(handle, algorithm).hexdigest()


def source_request(url: str) -> urllib.request.Request:
    """Build a request for ``url``, allowing only known schemes."""
    scheme = urllib.parse.urlsplit(url).scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        msg = f"Unsupported URL scheme '{scheme}' in '{url}'"
        raise SourceError(msg)
    return urllib.request.Request(  # noqa: S310
        url, headers={"User-Agent": USER_AGENT}
    )


def download_file(url: str, destination: Path) -> None:
    """Download ``url`` to ``destination``.

    Not atomic: callers pass a temporary path and rename it after
    verification.
    """
    request = source_request(url)
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with (
            urllib.request.urlopen(  # noqa: S310
                request,
                timeout=TIMEOUT_SECONDS,
            ) as response,
            destination.open("wb") as output,
        ):
            shutil.copyfileobj(response, output, CHUNK_SIZE)
    except OSError as exc:
        msg = f"Download failed for '{url}': {exc}"
        raise SourceError(msg) from exc


def latest_sha1(checksum_url: str, file_url: str) -> str:
    """Fetch the SHA-1 of ``file_url`` from a checksum file."""
    request = source_request(checksum_url)
    try:
        with urllib.request.urlopen(  # noqa: S310
            request, timeout=TIMEOUT_SECONDS
        ) as response:
            data = response.read(CHUNK_SIZE + 1)
        if len(data) > CHUNK_SIZE:
            msg = f"Checksum list is too large: '{checksum_url}'"
            raise SourceError(msg)
        contents = data.decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        msg = f"Cannot read checksums from '{checksum_url}': {exc}"
        raise SourceError(msg) from exc

    filename = urllib.parse.urlsplit(file_url).path.rsplit("/", 1)[-1]
    # Wikimedia lists dated filenames even under /latest/.
    filename_pattern = re.escape(filename).replace(
        re.escape("-latest-"), r"-[0-9]{8}-"
    )
    matches: list[str] = re.findall(
        rf"^([0-9a-f]{{40}})[ \t]+\*?{filename_pattern}\r?$",
        contents,
        flags=re.MULTILINE,
    )
    if len(matches) != 1:
        msg = f"Expected one SHA-1 for '{filename}' in '{checksum_url}'"
        raise SourceError(msg)
    return matches[0]


def fetch_verified(
    url: str, target: Path, item: SourceFile, algorithm: str, digest: str
) -> None:
    """Download ``url`` to ``target`` after the file checks."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
        part_path = Path(temporary) / target.name
        download_file(url, part_path)
        verify_file(part_path, item, algorithm, digest)
        part_path.replace(target)


def verify_file(
    file_path: Path, item: SourceFile, algorithm: str, digest: str
) -> None:
    """Raise ``SourceError`` if ``file_path`` fails its checks."""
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
    actual = compute_digest(file_path, algorithm)
    if actual != digest:
        msg = (
            f"SHA-{algorithm[3:]} mismatch for {file_path}: "
            f"expected {digest}, got {actual}"
        )
        raise SourceError(msg)


def is_valid(
    file_path: Path, item: SourceFile, algorithm: str, digest: str
) -> bool:
    """Return True if ``file_path`` passes its checks."""
    try:
        verify_file(file_path, item, algorithm, digest)
    except SourceError:
        return False
    return True


class SyncStatus(StrEnum):
    """What happened to one declared file."""

    OK = "ok"
    CACHED = "ok (cached)"
    DOWNLOADED = "downloaded"
    LOCAL_MISSING = "local copy missing"


@dataclass(frozen=True, slots=True)
class SyncResult:
    """Outcome of synchronising one declared file."""

    source_id: str
    path: str
    status: SyncStatus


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
