"""Web fetcher of the OJiKM dictionary."""

import html
import json
from typing import TYPE_CHECKING, Any

from polmorfex.source_modules.ojikm_slownik.constants import (
    EXAMPLES_HEADING_RE,
)
from polmorfex.sources.local_fetchers.http import fetch_json, html_to_lines
from polmorfex.sources.source_error import SourceError

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.sources.source_file import SourceFile
    from polmorfex.sources.source_manifest import SourceManifest


OJIKM_SLOWNIK_API = (
    "https://obserwatorium-mlodziezy.ujk.edu.pl/wp-json/wp/v2/posts"
    "?categories=2&per_page=100&page={page}"
)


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
