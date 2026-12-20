"""Data classes describing sources and their synchronisation."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.sources.enums import SyncStatus
    from polmorfex.sources.types import StorageMode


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


@dataclass(frozen=True, slots=True)
class SourceManifest:
    """Parsed provenance manifest for one external data source."""

    source_id: str
    name: str
    directory: Path
    files: tuple[SourceFile, ...]
    license_spdx: str | None = None


@dataclass(frozen=True, slots=True)
class SyncResult:
    """Outcome of synchronising one declared file."""

    source_id: str
    path: str
    status: SyncStatus
