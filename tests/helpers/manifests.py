"""Helpers for writing and reading source manifests (REF-397)."""

from typing import TYPE_CHECKING

from polmorfex.core.io import load_yaml

if TYPE_CHECKING:
    from pathlib import Path

from typing import TYPE_CHECKING, Any, cast

from polmorfex.core.io import (
    dump_yaml,
)


def sources_write_manifest(
    directory: Path,
    source_id: str,
    sha256: str = "a" * 64,
) -> Path:
    """Write a ``SOURCE.yaml`` with one file and return its path."""
    directory.mkdir(parents=True, exist_ok=True)
    manifest_path = directory / "SOURCE.yaml"
    manifest_path.write_text(
        f"id: {source_id}\nname: X\nfiles:\n"
        f"  - path: data.tsv\n    sha256: '{sha256}'\n",
        encoding="utf-8",
    )
    return manifest_path


def write_unsupported_source(sources_dir: Path) -> None:
    """Declare a source the registry has never heard of."""
    directory = sources_dir / "lexical" / "mystery"
    directory.mkdir()
    (directory / "SOURCE.yaml").write_text(
        f"id: mystery\nname: X\nfiles:\n  - path: m.tsv\n"
        f"    sha256: '{'0' * 64}'\n",
        encoding="utf-8",
    )


def singleton_lists_write_manifest(sources_dir: Path, source_id: str) -> None:
    """Write a minimal public ``SOURCE.yaml`` for ``source_id``."""
    directory = sources_dir / source_id
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "SOURCE.yaml").write_text(
        f"id: {source_id}\nname: {source_id}\nlicense: CC-BY-4.0\n"
        f"files:\n  - path: data.tsv\n    sha256: {'0' * 64}\n",
        encoding="utf-8",
    )


def load_yaml_mapping(text: str | bytes) -> dict[str, Any]:
    """Parse YAML ``text`` as a plain mapping for fixture assertions."""
    return cast("dict[str, Any]", load_yaml(text))


def write_manifest(directory: Path, names: list[str], storage: str) -> None:
    """Write a ``SOURCE.yaml`` that declares ``names``."""
    directory.mkdir(parents=True, exist_ok=True)
    files = [
        {
            "path": name,
            "storage": storage,
            "url": f"https://example.test/{name}",
            "sha256": "0" * 64,
        }
        for name in names
    ]
    source_manifest = {
        "id": directory.name,
        "name": directory.name,
        "license": {
            "spdx": "CC-BY-NC-SA-3.0"
            if directory.name == "polish_wfn"
            else "CC-BY-4.0"
        },
        "files": files,
    }
    (directory / "SOURCE.yaml").write_text(
        dump_yaml(source_manifest), encoding="utf-8"
    )


def write_manifest_text(tmp_path: Path, files: str) -> Path:
    """Write a ``demo`` manifest whose ``files`` block is ``files``."""
    manifest_path = tmp_path / "demo" / "SOURCE.yaml"
    manifest_path.parent.mkdir()
    manifest_path.write_text(
        f"id: demo\nname: Demo\nfiles:\n{files}", encoding="utf-8"
    )
    return manifest_path


def write_license_manifest(tmp_path: Path, source_id: str, spdx: str) -> Path:
    """Write a manifest declaring one license for ``source_id``."""
    directory = tmp_path / "lexical" / source_id
    directory.mkdir(parents=True)
    manifest_path = directory / "SOURCE.yaml"
    manifest_path.write_text(
        f"id: {source_id}\nname: X\nlicense:\n  spdx: {spdx}\n"
        f"files:\n  - path: data.tsv\n    sha256: '{'a' * 64}'\n",
        encoding="utf-8",
    )
    return manifest_path
