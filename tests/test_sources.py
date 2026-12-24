"""Tests for source manifest loading, fetching, and verification."""

import hashlib
import io
import json
import shutil
from pathlib import Path
from typing import TYPE_CHECKING

import msgspec
import pytest

from polmorfex.core.source_flags import PUBLIC_LICENSES, load_public_manifest
from polmorfex.sources import (
    SourceError,
    SyncResult,
    SyncStatus,
    compute_sha256,
    discover_manifests,
    download_file,
    find_manifest,
    load_manifest,
    sync_sources,
)
from polmorfex.sources.manifest_schema import ManifestSchema
from tests.test_helpers import (
    REPO_ROOT,
    SOURCES_DIR,
    sources_write_manifest,
    write_external_manifest,
)

if TYPE_CHECKING:
    from urllib.request import Request


def test_repo_manifests_parse_and_git_files_match_sha256() -> None:
    """All committed repository manifests parse and git files verify."""
    manifests = discover_manifests(SOURCES_DIR)
    ids = {manifest.source_id for manifest in manifests}
    assert {
        "morphynet",
        "unisegments_metamorphosis",
        "sgjp",
        "polimorf",
        "nkjp1m",
    } <= ids

    git_ids = {
        manifest.source_id
        for manifest in manifests
        if all(item.storage == "git" for item in manifest.files)
    }
    results = sync_sources(
        SOURCES_DIR,
        REPO_ROOT / "data" / "downloads",
        source_ids=git_ids,
        verify_only=True,
    )
    statuses = [result.status for result in results]
    assert statuses
    assert set(statuses) == {SyncStatus.OK}


def test_sync_sources_downloads_and_caches_external_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """External files download once, verify SHA-256, then use cache."""
    payload = b"kot\tkot\tsubst:sg:nom:m2\t\t\n"
    digest = hashlib.sha256(payload).hexdigest()

    sources_dir = tmp_path / "sources"
    downloads_dir = tmp_path / "downloads"
    src_dir = sources_dir / "lexical" / "demo"
    src_dir.mkdir(parents=True)
    (src_dir / "SOURCE.yaml").write_text(
        "\n".join(
            [
                "id: demo",
                "name: Demo Source",
                "files:",
                "  - path: demo.tab",
                "    storage: external",
                "    url: https://example.test/demo.tab",
                f"    sha256: {digest}",
                f"    bytes: {len(payload)}",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    calls: list[str] = []

    def fake_download(url: str, destination: Path) -> None:
        """Record the URL and write the payload to the destination."""
        calls.append(url)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(payload)

    monkeypatch.setattr(
        "polmorfex.sources.download.download_file", fake_download
    )

    first = list(sync_sources(sources_dir, downloads_dir))
    assert first == [SyncResult("demo", "demo.tab", SyncStatus.DOWNLOADED)]
    assert calls == ["https://example.test/demo.tab"]
    assert (
        compute_sha256(downloads_dir / "lexical" / "demo" / "demo.tab")
        == digest
    )

    second = list(sync_sources(sources_dir, downloads_dir))
    assert second == [SyncResult("demo", "demo.tab", SyncStatus.CACHED)]
    assert len(calls) == 1


def test_sync_sources_checks_local_snapshot(tmp_path: Path) -> None:
    """Fetch can continue when a local snapshot is absent."""
    data = b'{"headword": "siema"}\n'
    digest = hashlib.sha256(data).hexdigest()
    sources_dir = tmp_path / "sources"
    downloads_dir = tmp_path / "downloads"
    source_dir = sources_dir / "texts" / "demo"
    source_dir.mkdir(parents=True)
    (source_dir / "SOURCE.yaml").write_text(
        "id: demo\nname: Demo\nfiles:\n"
        "  - path: entries.jsonl\n    storage: local\n"
        f"    sha256: {digest}\n",
        encoding="utf-8",
    )
    assert list(sync_sources(sources_dir, downloads_dir)) == [
        SyncResult("demo", "entries.jsonl", SyncStatus.LOCAL_MISSING)
    ]
    with pytest.raises(SourceError, match="Missing source file"):
        list(sync_sources(sources_dir, downloads_dir, verify_only=True))

    target = downloads_dir / "texts" / "demo" / "entries.jsonl"
    target.parent.mkdir(parents=True)
    target.write_bytes(b'{"headword": "stare"}\n')
    assert list(sync_sources(sources_dir, downloads_dir)) == [
        SyncResult("demo", "entries.jsonl", SyncStatus.LOCAL_MISMATCH)
    ]
    with pytest.raises(SourceError, match="mismatch"):
        list(sync_sources(sources_dir, downloads_dir, verify_only=True))

    target.write_bytes(data)
    expected = [SyncResult("demo", "entries.jsonl", SyncStatus.OK)]
    assert list(sync_sources(sources_dir, downloads_dir)) == expected
    assert (
        list(sync_sources(sources_dir, downloads_dir, verify_only=True))
        == expected
    )


def test_sync_sources_refreshes_latest_dump(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Fetch updates the dump after checking the latest digest."""
    sources_dir = tmp_path / "sources"
    directory = sources_dir / "lexical" / "dump"
    directory.mkdir(parents=True)
    (directory / "SOURCE.yaml").write_text(
        "id: dump\nname: Dump\nfiles:\n"
        "  - path: a-latest-b.bz2\n"
        "    storage: external\n"
        "    url: https://example.org/latest/a-latest-b.bz2\n"
        "    sha1sums_url: https://example.org/latest/sha1sums.txt\n",
        encoding="utf-8",
    )
    manifest = find_manifest(sources_dir, "dump")
    (item,) = manifest.files
    assert item.url
    assert item.sha1sums_url
    downloads_dir = tmp_path / "downloads"
    target = downloads_dir / "lexical" / manifest.source_id / item.path
    requests: list[str] = []
    release = "20261201"
    published = archive = b"first dump"

    def fake_urlopen(request: Request, *, timeout: float) -> io.BytesIO:
        """Serve a fake response and record the requested URL."""
        assert timeout > 0
        assert request.get_header("User-agent", "").startswith("polmorfex ")
        url = request.full_url
        requests.append(url)
        if url == item.sha1sums_url:
            digest = hashlib.sha1(published, usedforsecurity=False).hexdigest()
            name = item.path.replace("latest", release)
            return io.BytesIO(f"{digest}  {name}\n".encode())
        assert url == item.url
        return io.BytesIO(archive)

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    assert next(sync_sources(sources_dir, downloads_dir)).status == (
        SyncStatus.DOWNLOADED
    )
    assert target.read_bytes() == published
    assert next(sync_sources(sources_dir, downloads_dir)).status == (
        SyncStatus.CACHED
    )
    assert requests == [item.sha1sums_url, item.url, item.sha1sums_url]

    release = "20270101"
    published = b"second dump"
    with pytest.raises(SourceError, match="SHA-1 mismatch"):
        list(sync_sources(sources_dir, downloads_dir))
    assert target.read_bytes() == archive
    assert list(target.parent.iterdir()) == [target]

    archive = published
    assert next(sync_sources(sources_dir, downloads_dir)).status == (
        SyncStatus.DOWNLOADED
    )
    assert target.read_bytes() == published
    assert (
        next(sync_sources(sources_dir, downloads_dir, verify_only=True)).status
        == SyncStatus.OK
    )


def test_sync_sources_rejects_checksum_mismatch(tmp_path: Path) -> None:
    """Verification fails loudly if a committed file is corrupted."""
    sources_dir = tmp_path / "sources"
    src_dir = sources_dir / "lexical" / "broken"
    src_dir.mkdir(parents=True)
    (src_dir / "sample.tsv").write_text("abc\n", encoding="utf-8")
    (src_dir / "SOURCE.yaml").write_text(
        "\n".join(
            [
                "id: broken",
                "name: Broken",
                "files:",
                "  - path: sample.tsv",
                '    sha256: "' + "0" * 64 + '"',
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    with pytest.raises(SourceError, match="SHA-256 mismatch"):
        list(
            sync_sources(sources_dir, tmp_path / "downloads", verify_only=True)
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
        load_manifest(manifest_path)


def test_load_manifest_rejects_malformed_sha256(tmp_path: Path) -> None:
    """A digest that is not 64 hex chars fails at parse time."""
    manifest_path = sources_write_manifest(tmp_path / "demo", "demo", "zz")

    with pytest.raises(SourceError, match="Invalid 'sha256'"):
        load_manifest(manifest_path)


def test_load_manifest_rejects_id_that_escapes_directory(
    tmp_path: Path,
) -> None:
    """The id names the download folder, so it cannot contain a path."""
    manifest_path = sources_write_manifest(tmp_path / "demo", "../../esc")

    with pytest.raises(SourceError, match="must equal its directory"):
        load_manifest(manifest_path)


def test_load_manifest_wraps_broken_yaml(tmp_path: Path) -> None:
    """Unparsable YAML is reported as a SourceError."""
    manifest_path = tmp_path / "SOURCE.yaml"
    manifest_path.write_text("a: [", encoding="utf-8")

    with pytest.raises(SourceError, match="Cannot read manifest"):
        load_manifest(manifest_path)


def test_discover_manifests_rejects_missing_directory(
    tmp_path: Path,
) -> None:
    """Verifying nothing must not look like success."""
    with pytest.raises(SourceError, match=r"No SOURCE\.yaml"):
        discover_manifests(tmp_path / "nope")


@pytest.mark.parametrize("error", [None, KeyboardInterrupt])
def test_failed_download_leaves_no_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    error: type[BaseException] | None,
) -> None:
    """A corrupt or interrupted download never reaches the target."""
    write_external_manifest(tmp_path / "sources", "https://example.test/x")

    def fake_download(_url: str, destination: Path) -> None:
        """Write corrupt bytes, optionally raising an error."""
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b"bad")
        if error is not None:
            raise error

    monkeypatch.setattr(
        "polmorfex.sources.download.download_file", fake_download
    )

    with pytest.raises(error or SourceError):
        list(sync_sources(tmp_path / "sources", tmp_path / "downloads"))
    assert list((tmp_path / "downloads" / "lexical" / "demo").iterdir()) == []


def test_download_network_error_is_source_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Network failures surface as SourceError with a timeout set."""
    seen: list[float] = []

    def fake_urlopen(_request: Request, timeout: float) -> None:
        """Record the timeout and raise TimeoutError."""
        seen.append(timeout)
        raise TimeoutError

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    with pytest.raises(SourceError, match="Download failed"):
        download_file("https://example.test/x", tmp_path / "x")
    assert seen == [60]


def test_find_manifest_rejects_id_present_in_two_groups(
    tmp_path: Path,
) -> None:
    """A source id belongs to exactly one group."""
    write_external_manifest(tmp_path, "https://example.test/x")
    shutil.copytree(tmp_path / "lexical", tmp_path / "other")

    with pytest.raises(SourceError, match="found 2"):
        find_manifest(tmp_path, "demo")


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
        load_manifest(manifest_path)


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


def test_custom_license_accepted_only_for_declaring_source(
    tmp_path: Path,
) -> None:
    """Only the source whose spec declares the license gets it."""
    assert "LicenseRef-plWordNet" not in PUBLIC_LICENSES

    plwordnet = write_license_manifest(
        tmp_path, "plwordnet", "LicenseRef-plWordNet"
    )
    assert load_public_manifest(plwordnet) is not None

    other = write_license_manifest(tmp_path, "sgjp", "LicenseRef-plWordNet")
    assert load_public_manifest(other) is None
