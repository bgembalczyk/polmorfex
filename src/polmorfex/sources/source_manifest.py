"""The ``SourceManifest`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

import msgspec
import yaml

from polmorfex.sources.manifest_schema import ManifestSchema
from polmorfex.sources.source_error import SourceError
from polmorfex.sources.source_file import SourceFile

if TYPE_CHECKING:
    from collections.abc import Collection
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class SourceManifest:
    """Parsed provenance manifest for one external data source."""

    source_id: str
    name: str
    directory: Path
    files: tuple[SourceFile, ...]
    license_spdx: str | None = None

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

    @classmethod
    def load_public(
        cls, manifest_path: Path, licenses: Collection[str]
    ) -> SourceManifest | None:
        """Load the manifest if its license is in ``licenses``."""
        manifest = cls.load(manifest_path)
        if manifest.license_spdx in licenses:
            return manifest
        return None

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
