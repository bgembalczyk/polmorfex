"""Loading and validation of ``SOURCE.yaml`` manifests."""

from pathlib import Path
from typing import TYPE_CHECKING, cast

import yaml

from polmorfex.sources.constants import REFERENCE_STEMS, SHA256_RE
from polmorfex.sources.dataclasses import SourceFile, SourceManifest
from polmorfex.sources.source_error import SourceError

if TYPE_CHECKING:
    from polmorfex.sources.types import StorageMode


def is_reference_file(declared_path: str) -> bool:
    """Tell whether a declared file is a reference, not a data file."""
    path = Path(declared_path)
    return path.suffix.lower() == ".pdf" or path.stem.lower() in (
        REFERENCE_STEMS
    )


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
        text = manifest_path.read_text(encoding="utf-8")
        raw = (
            yaml.load(text, Loader=yaml.CSafeLoader)
            if hasattr(yaml, "CSafeLoader")
            else yaml.safe_load(text)
        )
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
