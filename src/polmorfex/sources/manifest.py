"""Loading and validation of ``SOURCE.yaml`` manifests."""

from pathlib import Path
from typing import TYPE_CHECKING

from polmorfex.sources.constants import REFERENCE_STEMS, SHA256_RE
from polmorfex.sources.source_error import SourceError
from polmorfex.sources.source_file import SourceFile
from polmorfex.sources.source_manifest import SourceManifest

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
    return SourceFile.from_mapping(raw, ctx)


def load_manifest(manifest_path: Path) -> SourceManifest:
    """Load and validate a single ``SOURCE.yaml`` manifest."""
    return SourceManifest.load(manifest_path)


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
    return manifest.resolve_file(item, downloads_dir)


def raw_source_path(path: Path) -> Path:
    """Use a locally unpacked dictionary if its archive is absent."""
    if not path.is_file() and path.name.endswith((".tab.gz", ".jsonl.gz")):
        return path.with_suffix("")
    return path
