"""Tests for source manifest loading, fetching, and verification."""

import json
from pathlib import Path

import msgspec
import pytest

from polmorfex.core.source_flags import PUBLIC_LICENSES, public_licenses
from polmorfex.sources import (
    SourceError,
    SourceManifest,
    discover_manifests,
)
from polmorfex.sources.manifest_schema import ManifestSchema
from tests.test_helpers import (
    sources_write_manifest,
)


def test_load_manifest_rejects_external_without_url(tmp_path: Path) -> None:
    """External file entries without a URL fail manifest validation."""
    manifest_path = tmp_path / "bad" / "SOURCE.yaml"
    manifest_path.parent.mkdir()
    manifest_path.write_text(
        "\n".join(
            [
                "id: bad",
                "name: Bad",
                "files:",
                "  - path: data.gz",
                "    storage: external",
                "    sha256: " + "a" * 64,
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    with pytest.raises(SourceError, match="requires a 'url'"):
        SourceManifest.load(manifest_path)


def test_load_manifest_rejects_malformed_sha256(tmp_path: Path) -> None:
    """A digest that is not 64 hex chars fails at parse time."""
    manifest_path = sources_write_manifest(tmp_path / "demo", "demo", "zz")

    with pytest.raises(SourceError, match="Invalid 'sha256'"):
        SourceManifest.load(manifest_path)


def test_load_manifest_rejects_id_that_escapes_directory(
    tmp_path: Path,
) -> None:
    """The id names the download folder, so it cannot contain a path."""
    manifest_path = sources_write_manifest(tmp_path / "demo", "../../esc")

    with pytest.raises(SourceError, match="must equal its directory"):
        SourceManifest.load(manifest_path)


def test_load_manifest_wraps_broken_yaml(tmp_path: Path) -> None:
    """Unparsable YAML is reported as a SourceError."""
    manifest_path = tmp_path / "SOURCE.yaml"
    manifest_path.write_text("a: [", encoding="utf-8")

    with pytest.raises(SourceError, match="Cannot read manifest"):
        SourceManifest.load(manifest_path)


def test_discover_manifests_rejects_missing_directory(
    tmp_path: Path,
) -> None:
    """Verifying nothing must not look like success."""
    with pytest.raises(SourceError, match=r"No SOURCE\.yaml"):
        discover_manifests(tmp_path / "nope")


def write_manifest_text(tmp_path: Path, files: str) -> Path:
    """Write a ``demo`` manifest whose ``files`` block is ``files``."""
    manifest_path = tmp_path / "demo" / "SOURCE.yaml"
    manifest_path.parent.mkdir()
    manifest_path.write_text(
        f"id: demo\nname: Demo\nfiles:\n{files}", encoding="utf-8"
    )
    return manifest_path


@pytest.mark.parametrize(
    ("files", "message"),
    [
        (
            "  - path: a.txt\n    sha256: " + "a" * 64 + "\n    bytes: true\n",
            "bytes",
        ),
        (
            "  - path: a.txt\n    storage: nowhere\n    sha256: "
            + "a" * 64
            + "\n",
            "nowhere",
        ),
        (
            "  - path: a.txt\n    sha1sums_url: http://x/y\n",
            "requires external storage",
        ),
        ("  - path: a.txt\n", "Missing or invalid string field 'sha256'"),
        ("  []\n", "files"),
    ],
)
def test_load_manifest_reports_schema_violations(
    tmp_path: Path, files: str, message: str
) -> None:
    """The schema rejects malformed entries and says why."""
    manifest_path = write_manifest_text(tmp_path, files)

    with pytest.raises(SourceError, match=message):
        SourceManifest.load(manifest_path)


def test_manifest_json_schema_is_up_to_date() -> None:
    """The committed JSON Schema matches the schema classes."""
    path = Path(__file__).parents[1] / "docs" / "source-manifest.schema.json"

    committed = json.loads(path.read_text(encoding="utf-8"))

    current = json.loads(
        msgspec.json.encode(msgspec.json.schema(ManifestSchema))
    )
    assert committed == current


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


def test_load_public_accepts_public_license(tmp_path: Path) -> None:
    """A manifest whose license is on the public list loads."""
    path = write_license_manifest(tmp_path, "sgjp", "CC-BY-4.0")

    manifest = SourceManifest.load_public(path, public_licenses("sgjp"))
    assert manifest is not None


def test_load_public_rejects_unlisted_license(tmp_path: Path) -> None:
    """A license no registry entry declares makes it not public."""
    path = write_license_manifest(tmp_path, "sgjp", "MIT")

    manifest = SourceManifest.load_public(path, public_licenses("sgjp"))
    assert manifest is None


def test_custom_license_accepted_only_for_declaring_source(
    tmp_path: Path,
) -> None:
    """Only the source whose spec declares the license gets it."""
    assert "LicenseRef-plWordNet" not in PUBLIC_LICENSES

    plwordnet = write_license_manifest(
        tmp_path, "plwordnet", "LicenseRef-plWordNet"
    )
    accepted = SourceManifest.load_public(
        plwordnet, public_licenses("plwordnet")
    )
    assert accepted is not None

    other = write_license_manifest(tmp_path, "sgjp", "LicenseRef-plWordNet")
    refused = SourceManifest.load_public(other, public_licenses("sgjp"))
    assert refused is None


def test_load_public_raises_source_error_for_broken_manifest(
    tmp_path: Path,
) -> None:
    """A broken manifest still raises SourceError."""
    path = tmp_path / "SOURCE.yaml"
    path.write_text("a: [", encoding="utf-8")

    with pytest.raises(SourceError, match="Cannot read manifest"):
        SourceManifest.load_public(path, PUBLIC_LICENSES)
