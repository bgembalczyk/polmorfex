"""Web fetchers for OJiKM dictionary and quotation corpus."""

import html
import json
import re
from html.parser import HTMLParser
from typing import TYPE_CHECKING, Any, override

from polmorfex.sources.local_fetchers.http import (
    fetch_json,
    fetch_text,
    html_to_lines,
)
from polmorfex.sources.source_error import SourceError

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.sources.source_file import SourceFile
    from polmorfex.sources.source_manifest import SourceManifest

OJIKM_SLOWNIK_API = (
    "https://obserwatorium-mlodziezy.ujk.edu.pl/wp-json/wp/v2/posts"
    "?categories=2&per_page=100&page={page}"
)
OJIKM_KORPUS_URL = "https://obserwatorium-mlodziezy.ujk.edu.pl/korpus/"
OJIKM_KORPUS_TIMEOUT = 120
EXAMPLES_HEADING_RE = re.compile(r"Przykłady?\s+użyci[ań]:?", re.IGNORECASE)
MULTI_SPACE_RE = re.compile(r"[ \t\xa0]+")


def split_ojikm_content(content_html: str) -> tuple[str, str]:
    """Split an OJiKM entry body into ``(definition, examples)``."""
    lines = html_to_lines(content_html).splitlines()
    for idx, line in enumerate(lines):
        if EXAMPLES_HEADING_RE.fullmatch(line.strip()):
            definition = "\n".join(lines[:idx]).strip()
            examples = "\n".join(lines[idx + 1 :]).strip()
            return definition, examples
    return "\n".join(lines).strip(), ""


def parse_ojikm_post(post: dict[str, Any]) -> dict[str, Any]:
    """Convert one WordPress REST API post to an OJiKM record."""
    title_obj = post.get("title")
    raw_title = (
        title_obj.get("rendered", "") if isinstance(title_obj, dict) else ""
    )
    content_obj = post.get("content")
    raw_content = (
        content_obj.get("rendered", "")
        if isinstance(content_obj, dict)
        else ""
    )
    definition, examples = split_ojikm_content(str(raw_content))
    headword = html.unescape(html_to_lines(str(raw_title))).strip()
    return {
        "id": int(post["id"]),
        "headword": headword,
        "published_at": str(post.get("date", "")),
        "url": str(post.get("link", "")),
        "definition": definition,
        "examples": examples,
    }


def fetch_ojikm_slownik(
    _manifest: SourceManifest,
    _item: SourceFile,
    _downloads_dir: Path,
    destination: Path,
) -> None:
    """Fetch all posts from the OJiKM WordPress REST API."""
    first_page, headers = fetch_json(OJIKM_SLOWNIK_API.format(page=1))
    if not isinstance(first_page, list):
        msg = "Unexpected non-list response from OJiKM dictionary API"
        raise SourceError(msg)
    total_pages = int(headers.get("x-wp-totalpages", "1"))
    posts: list[dict[str, Any]] = [
        item for item in first_page if isinstance(item, dict)
    ]
    for page in range(2, total_pages + 1):
        batch, _ = fetch_json(OJIKM_SLOWNIK_API.format(page=page))
        if not isinstance(batch, list):
            msg = f"Unexpected non-list response on OJiKM API page {page}"
            raise SourceError(msg)
        posts.extend(item for item in batch if isinstance(item, dict))

    records = [parse_ojikm_post(post) for post in posts]
    records.sort(key=lambda row: int(row["id"]))
    with destination.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(
                json.dumps(record, ensure_ascii=False, separators=(",", ":"))
                + "\n"
            )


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
