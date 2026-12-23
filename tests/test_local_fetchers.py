"""Tests for built-in local source fetchers and the ratchet check."""

import hashlib
import json
from typing import TYPE_CHECKING

import pytest

from polmorfex.cli import build_parser
from polmorfex.pipeline.lifted_tables.registry import LIFTS
from polmorfex.source_modules.obserwatorium_uw.fetcher import (
    parse_uw_entry_page,
)
from polmorfex.source_modules.obserwatorium_uw.functions import uw_entries
from polmorfex.source_modules.ojikm_korpus.fetcher import (
    parse_ojikm_korpus_html,
)
from polmorfex.source_modules.ojikm_slownik.fetcher import parse_ojikm_post
from polmorfex.source_modules.slangu_pl.fetcher import parse_slangu_entry
from polmorfex.sources import (
    SourceError,
    SyncResult,
    SyncStatus,
    find_manifest,
    sync_sources,
)
from polmorfex.sources.local_fetchers import LOCAL_FETCHERS, LocalFetcher
from polmorfex.sources.manifest_update import (
    count_and_validate_jsonl,
    update_manifest_file_entry,
)

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.sources.source_file import SourceFile
    from polmorfex.sources.source_manifest import SourceManifest

MIN_EXPECTED_SLANGU_TAGS = 2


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
    ).encode("utf-8")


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
        destination.write_bytes(grown)

    monkeypatch.setitem(
        LOCAL_FETCHERS,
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
        destination.write_bytes(shrunk)

    monkeypatch.setitem(
        LOCAL_FETCHERS,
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
        destination.write_bytes(b"")

    monkeypatch.setitem(
        LOCAL_FETCHERS,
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
        destination.write_bytes(expected)

    monkeypatch.setitem(
        LOCAL_FETCHERS,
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


def test_parse_ojikm_post_and_korpus_html() -> None:
    """OJiKM dictionary and corpus parsers extract structured fields."""
    post = {
        "id": 62,
        "title": {"rendered": "banan"},
        "date": "2021-05-25T14:08:52",
        "link": "https://example.org/slownik/banan/",
        "content": {
            "rendered": (
                "<p>Definicja.</p>"
                "<p><strong>Przykład użycia</strong></p>"
                "<p><em>Ale banan!</em></p>"
            )
        },
    }
    parsed_post = parse_ojikm_post(post)
    assert parsed_post["headword"] == "banan"
    assert parsed_post["definition"] == "Definicja."
    assert parsed_post["examples"] == "Ale banan!"

    korpus_html = (
        "<table><thead><tr><th>Jednostka</th><th>Konteksty</th>"
        "<th>Dostęp</th><th>Źródło</th></tr></thead>"
        "<tr><td><a>galante</a></td>"
        "<td><p>ma być <strong>galante</strong></p></td>"
        "<td>14/07/2021</td>"
        "<td>internet <a href='https://x.test/1'>(link)</a></td></tr>"
        "</table>"
    )
    rows = parse_ojikm_korpus_html(korpus_html)
    assert rows == [
        {
            "id": 1,
            "unit": "galante",
            "context": "ma być galante",
            "accessed": "14/07/2021",
            "source": "internet",
            "source_url": "https://x.test/1",
        }
    ]


def test_parse_slangu_entry_handles_present_and_redirected() -> None:
    """Slangu parser handles valid entries and skips home redirects."""
    assert (
        parse_slangu_entry(
            412, "<h1>Słownik Slangu.pl</h1>", "https://www.slangu.pl/"
        )
        is None
    )
    html_doc = (
        '<h1>Baka</h1><span id="data">2009-08-10 02:05</span>'
        '<div id="znaczenie"><a href="z1">Głupek</a></div>'
        '<div id="tag"><a href="t1">Narkotyki</a> '
        '<a href="t2">Japonia</a></div>'
        '<div class="op"><ol><li>Definicja 1.</li></ol></div>'
        '<div class="op2"><ul><li>Przykład 1.</li></ul></div>'
    )
    record = parse_slangu_entry(
        1, html_doc, "https://www.slangu.pl/definicja,1,x"
    )
    assert record is not None
    assert record["headword"] == "Baka"
    assert len(record["tags"]) == MIN_EXPECTED_SLANGU_TAGS
    assert record["meaning_labels"] == ["Głupek"]
    assert record["definition"] == "Definicja 1."
    assert record["examples"] == "Przykład 1."


def test_parse_uw_entry_page_matches_lifted_tables_schema() -> None:
    """UW parser emits only keys accepted by ``lifted_tables``."""
    page_html = (
        '<div class="entry">'
        '  <div class="entry-row"><div class="title">Hasło</div>'
        '    <div class="value"><b></b>'
        '      <div class="tags">'
        '        <img class="tag-icon" title="Jednostka ciągła"/>'
        "      </div></div></div>"
        '  <div class="definitions">'
        '    <div class="definition">'
        '      <div class="entry-row"><div class="title">Definicja</div>'
        '        <div class="value"><strong>dziaders</strong> to osoba.'
        '          <div class="tags">'
        '            <img class="tag-icon" title="Zanotowane w WSJP"/>'
        "          </div></div></div>"
        "    </div>"
        "  </div>"
        '  <div class="entry-row"><div class="title">Hasło zgłoszone</div>'
        '    <div class="value">1 czerwca 2021</div></div>'
        '  <div class="entry-row">'
        '    <div class="title">Informacja graficzna w Google</div>'
        '    <div class="value"><a href="https://google.pl">G</a></div>'
        "  </div>"
        "</div>"
    )
    record = parse_uw_entry_page(
        42,
        "https://obserwatoriumjezykowe.uw.edu.pl/hasla/dziaders/",
        page_html,
    )
    assert record is not None
    assert record["headword"] == "dziaders"
    assert record["headword_source"] == "definition_strong"
    assert record["tags"] == [{"label": "Jednostka ciągła"}]
    assert record["fields"] == [
        {"label": "Hasło zgłoszone", "text": "1 czerwca 2021"}
    ]
    assert record["senses"] == [
        {
            "fields": [
                {
                    "label": "Definicja",
                    "text": "dziaders to osoba.",
                    "html": "<strong>dziaders</strong> to osoba.",
                }
            ],
            "tags": [{"label": "Zanotowane w WSJP"}],
        }
    ]
    raw_cells = {
        key: (
            json.dumps(val, ensure_ascii=False)
            if isinstance(val, (list, dict))
            else str(val)
        )
        for key, val in record.items()
    }
    lifted = LIFTS["obserwatorium_uw"].split_cells(raw_cells)
    assert lifted["headword"] == "dziaders"
    entries = list(uw_entries(record))
    assert len(entries) == 1
    assert entries[0].form == "dziaders"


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


def test_cli_fetch_accepts_allow_shrink() -> None:
    """``polmorfex fetch --allow-shrink`` parses cleanly."""
    parser = build_parser()
    args = parser.parse_args(["fetch", "--allow-shrink"])
    assert args.allow_shrink is True
