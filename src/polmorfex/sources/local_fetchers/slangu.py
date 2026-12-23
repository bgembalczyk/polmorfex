"""Web fetcher for the Slangu.pl slang dictionary."""

import json
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from typing import TYPE_CHECKING, Any, override

from polmorfex.sources.local_fetchers.http import (
    fetch_text,
    html_to_lines,
)
from polmorfex.sources.source_error import SourceError

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.sources.source_file import SourceFile
    from polmorfex.sources.source_manifest import SourceManifest

SLANGU_HOME_URL = "https://www.slangu.pl/"
SLANGU_ENTRY_URL = "https://www.slangu.pl/definicja,{entry_id},x"
SLANGU_HEADERS = {"Cookie": "wulg=1"}
SLANGU_ID_RE = re.compile(r"definicja,(\d+),")
SLANGU_WORKERS = 10
SLANGU_EXTRA_ID_MARGIN = 30
H1_RE = re.compile(r"<h1>(.*?)</h1>", re.DOTALL)
DATE_RE = re.compile(r'<span\s+id="data">(.*?)</span>', re.DOTALL)
DIV_ZNACZENIE_RE = re.compile(r'<div\s+id="znaczenie">(.*?)</div>', re.DOTALL)
DIV_TAG_RE = re.compile(r'<div\s+id="tag">(.*?)</div>', re.DOTALL)
DIV_OP_RE = re.compile(r'<div\s+class="op">(.*?)</div>', re.DOTALL)
DIV_OP2_RE = re.compile(r'<div\s+class="op2">(.*?)</div>', re.DOTALL)


class AnchorTextParser(HTMLParser):
    """Collect the visible text of ``<a>`` elements in a fragment."""

    def __init__(self) -> None:
        """Initialise anchor accumulator."""
        super().__init__(convert_charrefs=True)
        self.items: list[str] = []
        self._in_a = False
        self._parts: list[str] = []

    @override
    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        """Enter an anchor element."""
        del attrs
        if tag == "a":
            self._in_a = True
            self._parts = []

    @override
    def handle_endtag(self, tag: str) -> None:
        """Finish an anchor element and record its text."""
        if tag == "a" and self._in_a:
            text = " ".join("".join(self._parts).split())
            if text:
                self.items.append(text)
            self._in_a = False

    @override
    def handle_data(self, data: str) -> None:
        """Accumulate anchor label text."""
        if self._in_a:
            self._parts.append(data)


def _anchor_texts(fragment: str) -> list[str]:
    """Return the visible text of every ``<a>`` tag in ``fragment``."""
    parser = AnchorTextParser()
    parser.feed(fragment)
    parser.close()
    return parser.items


def parse_slangu_entry(
    entry_id: int, page_html: str, final_url: str
) -> dict[str, Any] | None:
    """Parse one Slangu.pl entry page; return ``None`` if absent."""
    if final_url.rstrip("/") == SLANGU_HOME_URL.rstrip("/"):
        return None
    h1_match = H1_RE.search(page_html)
    if h1_match is None:
        return None
    headword = html_to_lines(h1_match.group(1)).strip()
    if not headword or headword == "Słownik Slangu.pl":
        return None
    date_match = DATE_RE.search(page_html)
    published_at = (
        html_to_lines(date_match.group(1)).strip() if date_match else ""
    )
    zn_match = DIV_ZNACZENIE_RE.search(page_html)
    meaning_labels = _anchor_texts(zn_match.group(1)) if zn_match else []
    tag_match = DIV_TAG_RE.search(page_html)
    tags = _anchor_texts(tag_match.group(1)) if tag_match else []
    op_match = DIV_OP_RE.search(page_html)
    definition = html_to_lines(op_match.group(1)) if op_match else ""
    op2_match = DIV_OP2_RE.search(page_html)
    examples = html_to_lines(op2_match.group(1)) if op2_match else ""
    encoded = urllib.parse.quote_plus(headword)
    return {
        "id": entry_id,
        "headword": headword,
        "published_at": published_at,
        "definition": definition,
        "examples": examples,
        "tags": tags,
        "meaning_labels": meaning_labels,
        "url": f"https://www.slangu.pl/definicja,{entry_id},{encoded}",
    }


def _fetch_one_slangu_entry(entry_id: int) -> dict[str, Any] | None:
    """Download and parse a single Slangu.pl entry ID."""
    url = SLANGU_ENTRY_URL.format(entry_id=entry_id)
    page_html, _, final_url = fetch_text(url, headers=SLANGU_HEADERS)
    return parse_slangu_entry(entry_id, page_html, final_url)


def fetch_slangu_pl(
    _manifest: SourceManifest,
    _item: SourceFile,
    _downloads_dir: Path,
    destination: Path,
) -> None:
    """Scrape all public entries of Slangu.pl by numeric entry ID."""
    home_html, _, _ = fetch_text(SLANGU_HOME_URL, headers=SLANGU_HEADERS)
    ids = [int(match) for match in SLANGU_ID_RE.findall(home_html)]
    if not ids:
        msg = "Could not discover maximum entry ID on Slangu.pl home page"
        raise SourceError(msg)
    max_id = max(ids) + SLANGU_EXTRA_ID_MARGIN

    with ThreadPoolExecutor(max_workers=SLANGU_WORKERS) as pool:
        records = [
            parsed
            for parsed in pool.map(
                _fetch_one_slangu_entry, range(1, max_id + 1)
            )
            if parsed is not None
        ]

    records.sort(key=lambda row: int(row["id"]))
    with destination.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(
                json.dumps(record, ensure_ascii=False, separators=(",", ":"))
                + "\n"
            )
