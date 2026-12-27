"""The ``SourceManifest`` class."""

import warnings
from dataclasses import dataclass
from typing import TYPE_CHECKING

import msgspec
import yaml

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.functions import public_licenses
from polmorfex.sources.manifest_schema import ManifestSchema
from polmorfex.sources.source_error import SourceError
from polmorfex.sources.source_file import SourceFile

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable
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

    @classmethod
    def discover(cls, sources_dir: Path) -> list[SourceManifest]:
        """Discover and parse all ``SOURCE.yaml`` manifests.

        Sources live in ``<sources_dir>/<group>/<id>/``.
        """
        paths = sorted(sources_dir.glob("*/*/SOURCE.yaml"))
        if not paths:
            msg = f"No SOURCE.yaml manifests found in {sources_dir}"
            raise SourceError(msg)
        return [cls.load(path) for path in paths]

    @staticmethod
    def filter_ids(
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

    @classmethod
    def select(
        cls,
        sources_dir: Path,
        source_ids: Iterable[str] | None = None,
    ) -> list[SourceManifest]:
        """Choose the sources to run.

        ``None`` chooses every declared source except those in
        ``DISABLED_BY_DEFAULT``; an explicit selection may name them.

        The one selection every stage and ``fetch``/``verify`` use.
        It refuses unknown ids and sources without a registry entry.
        """
        manifests = cls.filter_ids(
            cls.discover(sources_dir),
            None if source_ids is None else set(source_ids),
        )
        if source_ids is None:
            manifests = [
                manifest
                for manifest in manifests
                if manifest.source_id not in DISABLED_BY_DEFAULT
            ]
            # A manifest whose source package is not installed is
            # skipped with a warning.
            for manifest in manifests:
                if manifest.source_id not in SPECS_BY_ID:
                    warnings.warn(
                        f"Skipping {manifest.source_id}: no source package",
                        stacklevel=2,
                    )
            manifests = [m for m in manifests if m.source_id in SPECS_BY_ID]
        cls.require_supported(manifest.source_id for manifest in manifests)
        return manifests

    @classmethod
    def public_ids(cls, sources_dir: Path) -> frozenset[str]:
        """Return the ids of sources whose values may be committed."""
        found: set[str] = set()
        for path in sources_dir.glob("*/*/SOURCE.yaml"):
            licenses = public_licenses(path.parent.name)
            manifest = cls.load_public(path, licenses)
            if manifest is not None:
                found.add(manifest.source_id)
        return frozenset(found)

    @staticmethod
    def require_supported(source_ids: Iterable[str]) -> None:
        """Raise ``SourceError`` for a source the registry lacks."""
        unsupported = sorted(set(source_ids) - SPECS_BY_ID.keys())
        if unsupported:
            msg = f"Unsupported source(s): {', '.join(unsupported)}"
            raise SourceError(msg)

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
