"""Tests for built-in local source fetchers and the ratchet check."""

import hashlib
import json
from typing import TYPE_CHECKING

import pytest

from polmorfex.sources import (
    SourceError,
    SyncResult,
    SyncStatus,
    find_manifest,
    sync_sources,
)
from polmorfex.sources.local_fetchers import LOCAL_FETCHERS, LocalFetcher
from polmorfex.sources.manifest_update import (
    FIELD_LINE_RE,
    PATH_LINE_RE,
    count_and_validate_jsonl,
    update_manifest_file_entry,
)

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.sources.source_file import SourceFile
    from polmorfex.sources.source_manifest import SourceManifest

from tests.test_helpers import parse_cli


def _write_local_manifest(
    sources_dir: Path,
    source_id: str,
    *,
    sha256: str,
    size_bytes: int,
    rows: int,
) -> Path:
    """Create a minimal ``storage: local`` manifest with row stats."""
    source_dir = sources_dir / "lexical" / source_id
    source_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = source_dir / "SOURCE.yaml"
    manifest_path.write_text(
        f"id: {source_id}\n"
        "name: Live Demo\n"
        "files:\n"
        "  - path: entries.jsonl\n"
        "    storage: local\n"
        f"    sha256: {sha256}\n"
        f"    bytes: {size_bytes}\n"
        "    columns:\n"
        "      - id\n"
        "      - headword\n"
        "    stats:\n"
        f"      rows: {rows}\n"
        "notes:\n"
        "  - >-\n"
        "    Preserved comment line.\n",
        encoding="utf-8",
    )
    return manifest_path


def _jsonl_bytes(rows: list[dict[str, object]]) -> bytes:
    """Encode ``rows`` as compact UTF-8 JSONL bytes."""
    return "".join(
        json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
        for row in rows
    ).encode()


def test_ratchet_accepts_growth_and_updates_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Live fetcher updates target and manifest when row count grows."""
    sources_dir = tmp_path / "sources"
    downloads_dir = tmp_path / "downloads"
    initial = _jsonl_bytes([{"id": 1, "headword": "alfa"}])
    grown = _jsonl_bytes(
        [
            {"id": 1, "headword": "alfa"},
            {"id": 2, "headword": "beta"},
        ]
    )
    manifest_path = _write_local_manifest(
        sources_dir,
        "live_demo",
        sha256=hashlib.sha256(initial).hexdigest(),
        size_bytes=len(initial),
        rows=1,
    )

    def build_grown(
        _manifest: SourceManifest,
        _item: SourceFile,
        _downloads: Path,
        destination: Path,
    ) -> None:
        """Write the grown snapshot to the destination."""
        destination.write_bytes(grown)

    monkeypatch.setitem(
        LOCAL_FETCHERS._items,  # noqa: SLF001
        "live_demo",
        {"entries.jsonl": LocalFetcher(build=build_grown, ratchet=True)},
    )

    first = list(sync_sources(sources_dir, downloads_dir))
    assert first == [
        SyncResult("live_demo", "entries.jsonl", SyncStatus.UPDATED)
    ]
    target = downloads_dir / "lexical" / "live_demo" / "entries.jsonl"
    assert target.read_bytes() == grown
    # Verify passes immediately against the updated manifest.
    verified = list(sync_sources(sources_dir, downloads_dir, verify_only=True))
    assert verified == [
        SyncResult("live_demo", "entries.jsonl", SyncStatus.OK)
    ]
    # Subsequent fetch uses the cached file without re-scraping.
    cached = list(sync_sources(sources_dir, downloads_dir))
    assert cached == [
        SyncResult("live_demo", "entries.jsonl", SyncStatus.CACHED)
    ]
    updated_manifest = find_manifest(sources_dir, "live_demo")
    assert updated_manifest.files[0].expected_rows == len(grown.splitlines())
    assert "Preserved comment line." in manifest_path.read_text("utf-8")


def test_ratchet_blocks_shrink_until_explicitly_allowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Shrinking live snapshot raises unless ``allow_shrink=True``."""
    sources_dir = tmp_path / "sources"
    downloads_dir = tmp_path / "downloads"
    old = _jsonl_bytes(
        [
            {"id": 1, "headword": "alfa"},
            {"id": 2, "headword": "beta"},
        ]
    )
    shrunk = _jsonl_bytes([{"id": 1, "headword": "alfa"}])
    _write_local_manifest(
        sources_dir,
        "shrink_demo",
        sha256=hashlib.sha256(old).hexdigest(),
        size_bytes=len(old),
        rows=2,
    )
    target = downloads_dir / "lexical" / "shrink_demo" / "entries.jsonl"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"stale-content\n")

    def build_shrunk(
        _manifest: SourceManifest,
        _item: SourceFile,
        _downloads: Path,
        destination: Path,
    ) -> None:
        """Write the shrunk snapshot to the destination."""
        destination.write_bytes(shrunk)

    monkeypatch.setitem(
        LOCAL_FETCHERS._items,  # noqa: SLF001
        "shrink_demo",
        {"entries.jsonl": LocalFetcher(build=build_shrunk, ratchet=True)},
    )

    with pytest.raises(SourceError, match="Ratchet check failed"):
        list(sync_sources(sources_dir, downloads_dir))
    # Existing local file was not clobbered on failure.
    assert target.read_bytes() == b"stale-content\n"

    accepted = list(
        sync_sources(sources_dir, downloads_dir, allow_shrink=True)
    )
    assert accepted == [
        SyncResult("shrink_demo", "entries.jsonl", SyncStatus.UPDATED)
    ]
    assert target.read_bytes() == shrunk
    assert (
        find_manifest(sources_dir, "shrink_demo").files[0].expected_rows == 1
    )


def test_ratchet_always_rejects_empty_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Empty snapshots are rejected even with ``allow_shrink=True``."""
    sources_dir = tmp_path / "sources"
    downloads_dir = tmp_path / "downloads"
    old = _jsonl_bytes([{"id": 1, "headword": "alfa"}])
    _write_local_manifest(
        sources_dir,
        "empty_demo",
        sha256=hashlib.sha256(old).hexdigest(),
        size_bytes=len(old),
        rows=1,
    )

    def build_empty(
        _manifest: SourceManifest,
        _item: SourceFile,
        _downloads: Path,
        destination: Path,
    ) -> None:
        """Write an empty snapshot to the destination."""
        destination.write_bytes(b"")

    monkeypatch.setitem(
        LOCAL_FETCHERS._items,  # noqa: SLF001
        "empty_demo",
        {"entries.jsonl": LocalFetcher(build=build_empty, ratchet=True)},
    )

    with pytest.raises(SourceError, match="empty"):
        list(sync_sources(sources_dir, downloads_dir, allow_shrink=True))


def test_deterministic_local_fetcher_verifies_exact_checksum(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Non-ratchet local fetchers enforce the exact manifest SHA-256."""
    sources_dir = tmp_path / "sources"
    downloads_dir = tmp_path / "downloads"
    expected = b"derivative\tgloss\ttype\taffix\nlabek\tlabrador\tsuf\t-ek\n"
    _write_local_manifest(
        sources_dir,
        "pdf_demo",
        sha256=hashlib.sha256(expected).hexdigest(),
        size_bytes=len(expected),
        rows=1,
    )

    def build_exact(
        _manifest: SourceManifest,
        _item: SourceFile,
        _downloads: Path,
        destination: Path,
    ) -> None:
        """Write the expected bytes to the destination."""
        destination.write_bytes(expected)

    monkeypatch.setitem(
        LOCAL_FETCHERS._items,  # noqa: SLF001
        "pdf_demo",
        {"entries.jsonl": LocalFetcher(build=build_exact, ratchet=False)},
    )

    first = list(sync_sources(sources_dir, downloads_dir))
    assert first == [
        SyncResult("pdf_demo", "entries.jsonl", SyncStatus.DOWNLOADED)
    ]
    second = list(sync_sources(sources_dir, downloads_dir))
    assert second == [
        SyncResult("pdf_demo", "entries.jsonl", SyncStatus.CACHED)
    ]


def test_manifest_update_and_jsonl_validation(tmp_path: Path) -> None:
    """Validator rejects missing columns; update keeps YAML format."""
    jsonl_path = tmp_path / "bad.jsonl"
    jsonl_path.write_text('{"id": 1}\n', encoding="utf-8")
    with pytest.raises(SourceError, match="Missing columns"):
        count_and_validate_jsonl(jsonl_path, ("id", "headword"))

    manifest_path = _write_local_manifest(
        tmp_path / "sources",
        "demo",
        sha256="0" * 64,
        size_bytes=10,
        rows=1,
    )
    update_manifest_file_entry(
        manifest_path,
        "entries.jsonl",
        sha256="a" * 64,
        size_bytes=20,
        rows=2,
    )
    updated = manifest_path.read_text(encoding="utf-8")
    assert f"sha256: {'a' * 64}" in updated
    assert "bytes: 20" in updated
    assert "rows: 2" in updated


def test_manifest_line_regexes_keep_positional_reads() -> None:
    """Manifest line regexes keep positional reads."""
    path_match = PATH_LINE_RE.match("  - path: entries.jsonl")
    assert path_match is not None
    assert path_match.group(1) == "  "
    assert path_match.group(2) == "entries.jsonl"
    assert PATH_LINE_RE.sub(r"\2", "  - path: x.jsonl") == "x.jsonl"
    field_match = FIELD_LINE_RE.match("  sha256: abc")
    assert field_match is not None
    assert field_match.groups() == ("  ", "sha256", " abc")
    assert FIELD_LINE_RE.sub(r"\1\2", "  key: val") == "  key"


def test_cli_fetch_accepts_allow_shrink() -> None:
    """``polmorfex fetch --allow-shrink`` parses cleanly."""
    _, parsed = parse_cli(["fetch", "--allow-shrink"])
    assert parsed["allow_shrink"] is True
