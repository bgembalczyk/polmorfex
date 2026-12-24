"""Loading and validation of ``SOURCE.yaml`` manifests."""

from pathlib import Path
from typing import TYPE_CHECKING

from polmorfex.sources.constants import REFERENCE_STEMS
from polmorfex.sources.source_error import SourceError
from polmorfex.sources.source_manifest import SourceManifest

if TYPE_CHECKING:
    from polmorfex.sources.source_file import SourceFile


def is_reference_file(declared_path: str) -> bool:
    """Tell whether a declared file is a reference, not a data file."""
    path = Path(declared_path)
    return path.suffix.lower() == ".pdf" or path.stem.lower() in (
        REFERENCE_STEMS
    )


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
