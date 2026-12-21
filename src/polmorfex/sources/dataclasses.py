"""Data classes describing sources and their synchronisation."""

import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, cast

import yaml

from polmorfex.sources.download import compute_sha256, latest_sha1
from polmorfex.sources.enums import SyncStatus
from polmorfex.sources.local_fetchers import local_fetcher_for
from polmorfex.sources.manifest_update import (
    count_and_validate_jsonl,
    update_manifest_file_entry,
    validate_ratchet,
)
from polmorfex.sources.source_error import SourceError

if TYPE_CHECKING:
    from polmorfex.sources.types import StorageMode


def _parse_optional_metadata(
    entry: dict[object, object],
) -> tuple[int | None, tuple[str, ...]]:
    """Extract optional ``stats.rows`` and ``columns`` from an entry."""
    expected_rows: int | None = None
    raw_stats = entry.get("stats")
    if isinstance(raw_stats, dict):
        raw_rows = raw_stats.get("rows")
        if isinstance(raw_rows, int) and not isinstance(raw_rows, bool):
            expected_rows = raw_rows

    columns: tuple[str, ...] = ()
    raw_columns = entry.get("columns")
    if isinstance(raw_columns, list) and all(
        isinstance(col, str) for col in raw_columns
    ):
        columns = tuple(raw_columns)
    return expected_rows, columns


@dataclass(frozen=True, slots=True)
class SourceFile:
    """Single file entry declared in a ``SOURCE.yaml`` manifest."""

    path: str
    sha256: str | None
    storage: StorageMode = "git"
    url: str | None = None
    expected_bytes: int | None = None
    expected_rows: int | None = None
    columns: tuple[str, ...] = ()
    sha1sums_url: str | None = None
    # The part of a dataset the file holds, e.g. ``train``.
    split: str = ""

    @classmethod
    def from_mapping(cls, raw: object, ctx: str) -> SourceFile:
        """Parse one file entry of a source manifest."""
        # Local import: manifest imports this module at module level.
        from polmorfex.sources.manifest import (  # noqa: PLC0415
            parse_checksums,
            require_str,
        )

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

        expected_rows, columns = _parse_optional_metadata(entry)

        return cls(
            path=path,
            sha256=sha256,
            storage=storage,
            url=url,
            expected_bytes=expected_bytes,
            expected_rows=expected_rows,
            columns=columns,
            sha1sums_url=sha1sums_url,
            split=raw_split,
        )

    def verify(self, file_path: Path, algorithm: str, digest: str) -> None:
        """Raise ``SourceError`` if ``file_path`` fails its checks."""
        # Local import: keeps download helpers out of import cycles.
        from polmorfex.sources.download import compute_digest  # noqa: PLC0415

        if not file_path.is_file():
            msg = f"Missing source file: {file_path}"
            raise SourceError(msg)
        if self.expected_bytes is not None:
            actual_bytes = file_path.stat().st_size
            if actual_bytes != self.expected_bytes:
                msg = (
                    f"Size mismatch for {file_path}: "
                    f"expected {self.expected_bytes}, got {actual_bytes}"
                )
                raise SourceError(msg)
        actual = compute_digest(file_path, algorithm)
        if actual != digest:
            msg = (
                f"SHA-{algorithm[3:]} mismatch for {file_path}: "
                f"expected {digest}, got {actual}"
            )
            raise SourceError(msg)

    def is_valid(self, file_path: Path, algorithm: str, digest: str) -> bool:
        """Return True if ``file_path`` passes its checks."""
        try:
            self.verify(file_path, algorithm, digest)
        except SourceError:
            return False
        return True

    def fetch_verified(
        self, url: str, target: Path, algorithm: str, digest: str
    ) -> None:
        """Download ``url`` to ``target`` after the file checks."""
        # Local import: tests patch ``download_file`` in its module.
        from polmorfex.sources.download import download_file  # noqa: PLC0415

        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
            part_path = Path(temporary) / target.name
            download_file(url, part_path)
            self.verify(part_path, algorithm, digest)
            part_path.replace(target)


@dataclass(frozen=True, slots=True)
class SourceManifest:
    """Parsed provenance manifest for one external data source."""

    source_id: str
    name: str
    directory: Path
    files: tuple[SourceFile, ...]
    license_spdx: str | None = None

    @property
    def manifest_path(self) -> Path:
        """Path of this source's ``SOURCE.yaml`` file."""
        return self.directory / "SOURCE.yaml"

    @classmethod
    def load(cls, manifest_path: Path) -> SourceManifest:
        """Load and validate a single ``SOURCE.yaml`` manifest."""
        # Local import: manifest imports this module at module level.
        from polmorfex.sources.manifest import (  # noqa: PLC0415
            parse_file_entry,
            require_str,
        )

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
        spdx = (
            license_info.get("spdx")
            if isinstance(license_info, dict)
            else None
        )
        return cls(
            source_id=source_id,
            name=name,
            directory=manifest_path.parent,
            files=files,
            license_spdx=spdx if isinstance(spdx, str) else None,
        )

    def resolve_file(self, item: SourceFile, downloads_dir: Path) -> Path:
        """Local filesystem path for one declared source file."""
        base = (
            downloads_dir / self.directory.parent.name / self.source_id
            if item.storage != "git"
            else self.directory
        )
        resolved_base = base.resolve()
        candidate = (base / item.path).resolve()
        if not candidate.is_relative_to(resolved_base):
            msg = f"Path '{item.path}' escapes source directory '{base}'"
            raise SourceError(msg)
        return candidate

    def declared_files(self, downloads_dir: Path, suffix: str) -> list[Path]:
        """Manifest's files whose name ends with ``suffix``."""
        paths = [
            self.resolve_file(item, downloads_dir)
            for item in self.files
            if item.path.endswith(suffix)
        ]
        if not paths:
            msg = f"Source '{self.source_id}' declares no {suffix} file"
            raise ValueError(msg)
        return paths

    def sync_local_file(
        self,
        item: SourceFile,
        downloads_dir: Path,
        algorithm: str,
        digest: str,
        *,
        allow_shrink: bool,
    ) -> SyncStatus:
        """Fetch or build a ``storage: local`` file with ratchet."""
        target = self.resolve_file(item, downloads_dir)
        fetcher = local_fetcher_for(self.source_id, item.path)
        if item.is_valid(target, algorithm, digest):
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
            fetcher.build(self, item, downloads_dir, part_path)
            if not fetcher.ratchet:
                item.verify(part_path, algorithm, digest)
                part_path.replace(target)
                return SyncStatus.DOWNLOADED
            actual_rows = count_and_validate_jsonl(part_path, item.columns)
            validate_ratchet(
                source_id=self.source_id,
                item_path=item.path,
                actual_rows=actual_rows,
                expected_rows=item.expected_rows,
                allow_shrink=allow_shrink,
            )
            matched = item.is_valid(part_path, algorithm, digest)
            actual_sha256 = compute_sha256(part_path)
            actual_bytes = part_path.stat().st_size
            part_path.replace(target)
        if matched:
            return SyncStatus.DOWNLOADED
        update_manifest_file_entry(
            self.manifest_path,
            item.path,
            sha256=actual_sha256,
            size_bytes=actual_bytes,
            rows=actual_rows,
        )
        return SyncStatus.UPDATED

    def sync_file(
        self,
        item: SourceFile,
        downloads_dir: Path,
        *,
        verify_only: bool,
        allow_shrink: bool = False,
    ) -> SyncStatus:
        """Verify one file, downloading it first if allowed."""
        target = self.resolve_file(item, downloads_dir)
        algorithm = "sha256"
        digest = item.sha256
        if item.sha1sums_url is not None and item.url is not None:
            algorithm = "sha1"
            digest = latest_sha1(item.sha1sums_url, item.url)
        if digest is None:
            msg = f"Missing checksum for {self.source_id}/{item.path}"
            raise SourceError(msg)
        if item.storage == "local" and not verify_only:
            return self.sync_local_file(
                item,
                downloads_dir,
                algorithm,
                digest,
                allow_shrink=allow_shrink,
            )
        if item.storage != "external" or verify_only:
            item.verify(target, algorithm, digest)
            return SyncStatus.OK
        if item.is_valid(target, algorithm, digest):
            return SyncStatus.CACHED
        if item.url is None:
            msg = f"External file {self.source_id}/{item.path} has no URL"
            raise SourceError(msg)
        item.fetch_verified(item.url, target, algorithm, digest)
        return SyncStatus.DOWNLOADED


@dataclass(frozen=True, slots=True)
class SyncResult:
    """Outcome of synchronising one declared file."""

    source_id: str
    path: str
    status: SyncStatus
