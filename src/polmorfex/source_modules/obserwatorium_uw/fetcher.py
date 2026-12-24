"""Local fetcher of the Observatory UW dictionary."""

import html
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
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

UW_API_URL = (
    "https://obserwatoriumjezykowe.uw.edu.pl/wp-json/wp/v2/entry"
    "?per_page=100&page={page}&_fields=id,link,slug"
)
UW_ID_LOOKUP_URL = (
    "https://obserwatoriumjezykowe.uw.edu.pl/?post_type=entry&p={entry_id}"
)
UW_WORKERS = 4
UW_API_WORKERS = 2
UW_PROGRESS_STEP = 100
UW_GOOGLE_SKIP = frozenset(
    {
        "informacja graficzna w google",
        "informacja frekwencyjna w google",
    }
)
DIV_TOKEN_RE = re.compile(
    r"<(?P<slash>/?)div\b(?P<attrs>[^>]*)>", re.IGNORECASE
)
CLASS_ATTR_RE = re.compile(r'class\s*=\s*"(?P<value>[^"]*)"', re.IGNORECASE)
BOLD_RE = re.compile(
    r"<b\b[^>]*>(?P<content>.*?)</b>", re.IGNORECASE | re.DOTALL
)
STRONG_RE = re.compile(
    r"<strong\b[^>]*>(?P<content>.*?)</strong>", re.IGNORECASE | re.DOTALL
)
BAD_BR_RE = re.compile(r"</br\s*>", re.IGNORECASE)
TAG_BLOCK_RE = re.compile(
    r'<div\s+class="tags"[^>]*>.*?</div>', re.IGNORECASE | re.DOTALL
)


class TagIconParser(HTMLParser):
    """Extract ``title`` attributes from ``<img class="tag-icon">``."""

    def __init__(self) -> None:
        """Initialise tag label accumulator."""
        super().__init__()
        self.labels: list[str] = []

    @override
    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        """Collect ``title`` of tag icon images."""
        if tag != "img":
            return
        attr_map = dict(attrs)
        classes = (attr_map.get("class") or "").split()
        title = (attr_map.get("title") or "").strip()
        if "tag-icon" in classes and title:
            self.labels.append(title)


def _extract_tags(fragment: str) -> list[dict[str, str]]:
    """Return ``[{"label": ...}]`` for all tag icons in ``fragment``."""
    parser = TagIconParser()
    parser.feed(fragment)
    parser.close()
    return [{"label": label} for label in parser.labels]


def _div_classes(attr_text: str) -> set[str]:
    """Return CSS class names from a ``<div>`` attribute string."""
    match = CLASS_ATTR_RE.search(attr_text)
    if match is None:
        return set()
    return set(match.group(1).split())


def _extract_div_contents(fragment: str, target_class: str) -> list[str]:
    """Return inner HTML of top-level ``<div class=...>`` blocks."""
    results: list[str] = []
    depth = 0
    capture_depth: int | None = None
    content_start = 0
    for match in DIV_TOKEN_RE.finditer(fragment):
        is_close = bool(match.group(1))
        if not is_close:
            depth += 1
            if capture_depth is None and target_class in _div_classes(
                match.group(2)
            ):
                capture_depth = depth
                content_start = match.end()
        else:
            if capture_depth is not None and depth == capture_depth:
                results.append(fragment[content_start : match.start()])
                capture_depth = None
            depth = max(0, depth - 1)
    return results


def _strip_div_blocks(fragment: str, target_class: str) -> str:
    """Remove all ``<div class=target_class>...</div>`` blocks."""
    out: list[str] = []
    cursor = 0
    depth = 0
    skip_depth: int | None = None
    for match in DIV_TOKEN_RE.finditer(fragment):
        is_close = bool(match.group(1))
        if not is_close:
            depth += 1
            if skip_depth is None and target_class in _div_classes(
                match.group(2)
            ):
                out.append(fragment[cursor : match.start()])
                skip_depth = depth
        else:
            if skip_depth is not None and depth == skip_depth:
                cursor = match.end()
                skip_depth = None
            depth = max(0, depth - 1)
    if skip_depth is None:
        out.append(fragment[cursor:])
    return "".join(out)


def _normalise_field_html(value_html: str) -> tuple[str, str]:
    """Return ``(plain_text, clean_html)`` for a UW field value."""
    without_tags = TAG_BLOCK_RE.sub("", value_html).strip()
    normalised_html = BAD_BR_RE.sub("<br/>", without_tags).strip()
    plain = html_to_lines(normalised_html)
    return plain, normalised_html


def _parse_entry_row(
    row_html: str,
) -> tuple[str, str, str, list[dict[str, str]]] | None:
    """Parse one ``entry-row`` into ``(label, text, html, tags)``."""
    titles = _extract_div_contents(row_html, "title")
    values = _extract_div_contents(row_html, "value")
    if not titles or not values:
        return None
    label = html_to_lines(titles[0]).strip()
    if not label:
        return None
    value_html = values[0]
    tags = _extract_tags(value_html)
    plain, clean_html = _normalise_field_html(value_html)
    return label, plain, clean_html, tags


def _build_field_dict(
    label: str, plain: str, clean_html: str, *, keep_html: bool
) -> dict[str, str]:
    """Build a UW field dict with only non-empty allowed keys."""
    field: dict[str, str] = {"label": label}
    if plain:
        field["text"] = plain
    if keep_html and clean_html and clean_html != plain:
        field["html"] = clean_html
    return field


def _parse_senses(definitions_html: str) -> list[dict[str, Any]]:
    """Parse ``<div class="definition">`` blocks into ``senses``."""
    senses: list[dict[str, Any]] = []
    for def_html in _extract_div_contents(definitions_html, "definition"):
        sense_fields: list[dict[str, str]] = []
        sense_tags: list[dict[str, str]] = []
        for row_html in _extract_div_contents(def_html, "entry-row"):
            parsed = _parse_entry_row(row_html)
            if parsed is None:
                continue
            label, plain, clean_html, tags = parsed
            sense_tags.extend(tags)
            field = _build_field_dict(label, plain, clean_html, keep_html=True)
            if len(field) > 1:
                sense_fields.append(field)
        sense: dict[str, Any] = {"fields": sense_fields}
        if sense_tags:
            sense["tags"] = sense_tags
        if sense_fields or sense_tags:
            senses.append(sense)
    return senses


def _recover_headword(senses: list[dict[str, Any]]) -> str:
    """Recover a blank headword from the first definition emphasis."""
    for sense in senses:
        for field in sense.get("fields", []):
            if field.get("label") != "Definicja":
                continue
            source_html = field.get("html", "")
            match = STRONG_RE.search(source_html)
            if match:
                candidate = html_to_lines(match.group(1)).strip()
                if candidate:
                    return candidate
    return ""


def _merge_field(
    fields_by_label: dict[str, dict[str, str]],
    label: str,
    field: dict[str, str],
) -> None:
    """Insert or merge a labelled field into ``fields_by_label``."""
    if label not in fields_by_label:
        fields_by_label[label] = field
        return
    existing = fields_by_label[label]
    if "text" in field:
        prev_text = existing.get("text", "")
        existing["text"] = (
            f"{prev_text}\n{field['text']}".strip()
            if prev_text
            else field["text"]
        )
    if "html" in field:
        prev_html = existing.get("html", "")
        existing["html"] = (
            f"{prev_html}<br/>{field['html']}" if prev_html else field["html"]
        )


def _parse_outer_rows(
    outer_html: str,
) -> tuple[str, list[dict[str, str]], list[dict[str, str]]]:
    """Parse headword, entry tags and top-level fields of a UW entry."""
    headword = ""
    entry_tags: list[dict[str, str]] = []
    fields_by_label: dict[str, dict[str, str]] = {}

    for row_html in _extract_div_contents(outer_html, "entry-row"):
        parsed = _parse_entry_row(row_html)
        if parsed is None:
            continue
        label, plain, clean_html, tags = parsed
        if label == "Hasło":
            bold = BOLD_RE.search(clean_html)
            headword = (
                html.unescape(html_to_lines(bold.group(1))).strip()
                if bold
                else plain
            )
            entry_tags.extend(tags)
            continue
        if label.lower() in UW_GOOGLE_SKIP:
            continue
        field = _build_field_dict(label, plain, clean_html, keep_html=True)
        if len(field) > 1:
            _merge_field(fields_by_label, label, field)

    return headword, entry_tags, list(fields_by_label.values())


def parse_uw_entry_page(
    entry_id: int,
    url: str,
    page_html: str,
    *,
    lookup_url: str | None = None,
) -> dict[str, Any] | None:
    """Parse one OJ UW entry HTML page into a canonical JSON object."""
    entry_blocks = _extract_div_contents(page_html, "entry")
    if not entry_blocks:
        return None
    entry_html = entry_blocks[0]
    senses: list[dict[str, Any]] = []
    for def_block in _extract_div_contents(entry_html, "definitions"):
        senses.extend(_parse_senses(def_block))

    outer_html = _strip_div_blocks(entry_html, "definitions")
    headword, entry_tags, fields = _parse_outer_rows(outer_html)
    record: dict[str, Any] = {
        "id": entry_id,
        "headword": headword,
        "url": url,
        "tags": entry_tags,
        "fields": fields,
        "senses": senses,
    }
    if not headword:
        recovered = _recover_headword(senses)
        if recovered:
            record["headword"] = recovered
            record["headword_source"] = "definition_strong"
    if lookup_url is not None:
        record["lookup_url"] = lookup_url
    return record


def _list_uw_entries() -> list[tuple[int, str]]:
    """Fetch all published ``(id, link)`` pairs from the WP API."""
    first_page, headers = fetch_json(UW_API_URL.format(page=1))
    if not isinstance(first_page, list):
        msg = "Unexpected non-list response from OJ UW entry API"
        raise SourceError(msg)
    total_pages = int(headers.get("x-wp-totalpages", "1"))
    raw_items: list[dict[str, Any]] = [
        item for item in first_page if isinstance(item, dict)
    ]

    def fetch_page(page: int) -> list[dict[str, Any]]:
        """Fetch one page of entries from the WP API."""
        response, _ = fetch_json(UW_API_URL.format(page=page))
        if not isinstance(response, list):
            error = f"Unexpected non-list response on OJ UW API page {page}"
            raise SourceError(error)
        return [item for item in response if isinstance(item, dict)]

    if total_pages > 1:
        with ThreadPoolExecutor(max_workers=UW_API_WORKERS) as pool:
            for batch in pool.map(fetch_page, range(2, total_pages + 1)):
                raw_items.extend(batch)

    entries: list[tuple[int, str]] = []
    seen_ids: set[int] = set()
    for item in raw_items:
        entry_id = int(item["id"])
        if entry_id in seen_ids:
            continue
        seen_ids.add(entry_id)
        entries.append((entry_id, str(item.get("link", ""))))
    entries.sort(key=lambda pair: pair[0])
    return entries


def _fetch_one_uw_entry(item: tuple[int, str]) -> dict[str, Any] | None:
    """Download and parse one OJ UW entry, falling back to ID lookup."""
    entry_id, permalink = item
    if permalink:
        try:
            page_html, _, _ = fetch_text(permalink)
            parsed = parse_uw_entry_page(entry_id, permalink, page_html)
            if parsed is not None:
                return parsed
        except SourceError:
            pass

    fallback_url = UW_ID_LOOKUP_URL.format(entry_id=entry_id)
    try:
        page_html, _, final_url = fetch_text(fallback_url)
    except SourceError:
        return None
    return parse_uw_entry_page(
        entry_id,
        permalink or final_url,
        page_html,
        lookup_url=fallback_url,
    )


def fetch_obserwatorium_uw(
    _manifest: SourceManifest,
    _item: SourceFile,
    _downloads_dir: Path,
    destination: Path,
) -> None:
    """Scrape all reachable entries of Obserwatorium Językowe UW."""
    entries = _list_uw_entries()
    total = len(entries)
    records: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=UW_WORKERS) as pool:
        for done, parsed in enumerate(
            pool.map(_fetch_one_uw_entry, entries), start=1
        ):
            if parsed is not None:
                records.append(parsed)
            if done % UW_PROGRESS_STEP == 0 or done == total:
                sys.stderr.write(
                    f"obserwatorium_uw: {done}/{total} pages processed\n"
                )
                sys.stderr.flush()

    records.sort(key=lambda row: int(row["id"]))
    with destination.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(
                json.dumps(record, ensure_ascii=False, separators=(",", ":"))
                + "\n"
            )
