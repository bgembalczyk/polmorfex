"""Fingerprinting and manifest helpers for managed runs."""

import hashlib
import json
import sys
from dataclasses import fields
from importlib.metadata import version
from typing import TYPE_CHECKING, Any

import yaml

from polmorfex.core.io.constants import RUN_MANIFEST_FILENAME
from polmorfex.pipeline.run_manifest.constants import CODE_GROUPS, PACKAGE
from polmorfex.sources import (
    compute_sha256,
    is_reference_file,
    raw_source_path,
    resolve_file_path,
)

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from _typeshed import DataclassInstance

    from polmorfex.sources import SourceManifest


def value_digest(value: object) -> str:
    """Return the SHA-256 of ``value`` serialized as JSON."""
    encoded = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def code_files(path: Path) -> Iterable[Path]:
    """Return the Python files under ``path``, or ``path`` itself."""
    return sorted(path.rglob("*.py")) if path.is_dir() else [path]


def code_fingerprint(stage: str) -> str:
    """Fingerprint stage code and shared working tree modules."""
    paths = [PACKAGE / "core", PACKAGE / "readers", PACKAGE / "sources"]
    paths.extend(PACKAGE / "pipeline" / name for name in CODE_GROUPS[stage])
    return value_digest(
        {
            file.relative_to(PACKAGE).as_posix(): compute_sha256(file)
            for path in paths
            for file in code_files(path)
        }
    )


def runtime_fingerprint() -> dict[str, str]:
    """Capture the interpreter and locked runtime dependencies."""
    runtime = {
        "python": sys.version,
        "pyyaml": version("PyYAML"),
        "pyarrow": version("pyarrow"),
        "duckdb": version("duckdb"),
    }
    for name in ("pyproject.toml", "uv.lock"):
        path = PACKAGE.parents[1] / name
        if path.is_file():
            runtime[name] = compute_sha256(path)
    return runtime


def stage_parameters(options: DataclassInstance) -> dict[str, object]:
    """Select semantic parameters, separating paths and worker count."""
    return {
        item.name: getattr(options, item.name)
        for item in fields(options)
        if not item.name.endswith("_dir")
        and item.name not in {"workers", "source_ids", "sources"}
    }


def manifest_fingerprints(
    manifests: Iterable[SourceManifest],
) -> dict[str, str]:
    """Hash source manifests, including licenses and versions."""
    return {
        manifest.source_id: compute_sha256(manifest.directory / "SOURCE.yaml")
        for manifest in manifests
    }


def source_fingerprints(
    manifests: Iterable[SourceManifest], downloads_dir: Path
) -> dict[str, str | None]:
    """Hash accessible inputs without requiring missing archives."""
    result: dict[str, str | None] = {}
    for manifest in manifests:
        for item in manifest.files:
            if is_reference_file(item.path):
                continue
            path = raw_source_path(
                resolve_file_path(manifest, item, downloads_dir)
            )
            result[f"{manifest.source_id}/{item.path}"] = (
                compute_sha256(path) if path.is_file() else None
            )
    return result


def output_hashes(directory: Path) -> dict[str, str]:
    """Map the output files of ``directory`` to their SHA-256."""
    return {
        path.relative_to(directory).as_posix(): compute_sha256(path)
        for path in sorted(directory.rglob("*"))
        if path.is_file() and path != directory / RUN_MANIFEST_FILENAME
    }


def read_yaml(path: Path) -> dict[str, Any]:
    """Read a YAML mapping, or raise ``ValueError`` if unusable."""
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        msg = f"Missing or unreadable pipeline manifest: {path}"
        raise ValueError(msg) from exc
    if not isinstance(value, dict):
        msg = f"Invalid pipeline manifest: {path}"
        raise ValueError(msg)  # noqa: TRY004 - invalid serialized data
    return value


def declared_outputs(value: object) -> Iterable[tuple[str, str]]:
    """Yield the ``(path, sha256)`` pairs declared in ``value``."""
    if isinstance(value, dict):
        if isinstance(value.get("path"), str) and isinstance(
            value.get("sha256"), str
        ):
            yield value["path"], value["sha256"]
        for child in value.values():
            yield from declared_outputs(child)
    elif isinstance(value, list):
        for child in value:
            yield from declared_outputs(child)


def raw_files(summary: dict[str, Any]) -> dict[str, str]:
    """Map the raw input files of a summary to their SHA-256."""
    return {
        f"{source}/{name}": info["sha256"]
        for source, files in summary["input_files"].items()
        for name, info in files.items()
    }
