"""The ``SourceManifest`` class."""

import tempfile
from dataclasses import dataclass
from pathlib import Path

import msgspec
import yaml

from polmorfex.sources.download import compute_sha256, latest_sha1
from polmorfex.sources.enums import SyncStatus
from polmorfex.sources.local_fetchers import local_fetcher_for
from polmorfex.sources.manifest_schema import ManifestSchema
from polmorfex.sources.manifest_update import (
    count_and_validate_jsonl,
    update_manifest_file_entry,
    validate_ratchet,
)
from polmorfex.sources.source_error import SourceError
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
        try:
            schema = msgspec.convert(raw, ManifestSchema, strict=True)
        except msgspec.ValidationError as exc:
            msg = f"Invalid manifest {ctx}: {exc}"
            raise SourceError(msg) from exc
        if schema.source_id != manifest_path.parent.name:
            msg = f"Manifest {ctx}: 'id' must equal its directory name"
            raise SourceError(msg)
        return cls(
            source_id=schema.source_id,
            name=schema.name,
            directory=manifest_path.parent,
            files=tuple(SourceFile.from_schema(f) for f in schema.files),
            license_spdx=schema.license.spdx if schema.license else None,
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
