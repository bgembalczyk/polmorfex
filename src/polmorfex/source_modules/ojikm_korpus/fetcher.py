"""Web fetcher of the OJiKM quotation corpus."""

import json
import re
from html.parser import HTMLParser
from typing import TYPE_CHECKING, Any, override

from polmorfex.sources.local_fetchers.http import fetch_text
from polmorfex.sources.local_fetchers.ojikm import MULTI_SPACE_RE

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.sources.source_file import SourceFile
    from polmorfex.sources.source_manifest import SourceManifest


OJIKM_KORPUS_URL = "https://obserwatorium-mlodziezy.ujk.edu.pl/korpus/"


OJIKM_KORPUS_TIMEOUT = 120


class KorpusTableParser(HTMLParser):
    """Parse rows of the OJiKM quotation corpus HTML table."""

    def __init__(self) -> None:
        """Initialise parser state for one table."""
        super().__init__(convert_charrefs=True)
        self.rows: list[tuple[list[str], list[str | None]]] = []
        self._in_table = False
        self._in_tr = False
        self._in_td = False
        self._cells: list[str] = []
        self._links: list[str | None] = []
        self._cell_parts: list[str] = []
        self._cell_link: str | None = None

    @override
    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        """Track table, row, cell and anchor elements."""
        if tag == "table" and not self._in_table:
            self._in_table = True
        elif self._in_table and tag == "tr":
            self._in_tr = True
            self._cells = []
            self._links = []
        elif self._in_tr and tag == "td":
            self._in_td = True
            self._cell_parts = []
            self._cell_link = None
        elif self._in_td and tag == "a" and self._cell_link is None:
            href = dict(attrs).get("href")
            if href:
                self._cell_link = href.strip()
        elif self._in_td and tag == "br":
            self._cell_parts.append(" ")

    @override
    def handle_endtag(self, tag: str) -> None:
        """Close cells, rows and the first table."""
        if tag == "td" and self._in_td:
            text = MULTI_SPACE_RE.sub(" ", "".join(self._cell_parts)).strip()
            self._cells.append(text)
            self._links.append(self._cell_link)
            self._in_td = False
        elif tag == "tr" and self._in_tr:
            if self._cells:
                self.rows.append((self._cells, self._links))
            self._in_tr = False
        elif tag == "table" and self._in_table:
            self._in_table = False

    @override
    def handle_data(self, data: str) -> None:
        """Collect text inside ``<td>`` elements."""
        if self._in_td:
            self._cell_parts.append(data)


def parse_ojikm_korpus_html(page_html: str) -> list[dict[str, Any]]:
    """Extract corpus unit records from the OJiKM corpus HTML page."""
    parser = KorpusTableParser()
    parser.feed(page_html)
    parser.close()
    records: list[dict[str, Any]] = []
    min_columns = 4
    for row_number, (cells, links) in enumerate(parser.rows, start=1):
        if len(cells) < min_columns:
            continue
        source_text = re.sub(r"\s*\(link\)\s*$", "", cells[3]).strip()
        records.append(
            {
                "id": row_number,
                "unit": cells[0],
                "context": cells[1],
                "accessed": cells[2],
                "source": source_text,
                "source_url": links[3] or "",
            }
        )
    return records


def fetch_ojikm_korpus(
    _manifest: SourceManifest,
    _item: SourceFile,
    _downloads_dir: Path,
    destination: Path,
) -> None:
    """Fetch the OJiKM quotation corpus table and write JSONL."""
    page_html, _, _ = fetch_text(
        OJIKM_KORPUS_URL, timeout=OJIKM_KORPUS_TIMEOUT
    )
    records = parse_ojikm_korpus_html(page_html)
    with destination.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(
                json.dumps(record, ensure_ascii=False, separators=(",", ":"))
                + "\n"
            )
