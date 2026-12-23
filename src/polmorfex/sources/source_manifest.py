"""The ``SourceManifest`` class."""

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
    from polmorfex.sources.source_file import SourceFile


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
        # Local import breaks the cycle: polmorfex.sources.manifest
        # imports SourceManifest from this module at module level.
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
