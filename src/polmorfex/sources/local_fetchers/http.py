"""Shared HTTP and HTML parsing helpers for local web fetchers."""

import json
import re
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from typing import Any, override

from polmorfex.sources.constants import TIMEOUT_SECONDS
from polmorfex.sources.download import source_request
from polmorfex.sources.source_error import SourceError

DEFAULT_RETRIES = 3
RETRY_BACKOFF_SECONDS = 1.0
RETRYABLE_HTTP_CODES = frozenset({429, 500, 502, 503, 504})
BLOCK_TAGS = frozenset(
    {
        "p",
        "div",
        "li",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "blockquote",
        "tr",
    }
)
MULTI_SPACE_RE = re.compile(r"[ \t\xa0]+")


def fetch_bytes(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: int = TIMEOUT_SECONDS,
    retries: int = DEFAULT_RETRIES,
) -> tuple[bytes, dict[str, str], str]:
    """Fetch ``url`` with retries and return body, headers, URL."""
    last_error: Exception | None = None
    for attempt in range(retries):
        request = source_request(url)
        if headers:
            for key, value in headers.items():
                request.add_header(key, value)
        try:
            with urllib.request.urlopen(  # noqa: S310
                request, timeout=timeout
            ) as response:
                body = response.read()
                resp_headers = {
                    k.lower(): v for k, v in response.headers.items()
                }
                return body, resp_headers, response.geturl()
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code not in RETRYABLE_HTTP_CODES or attempt + 1 == retries:
                msg = f"HTTP {exc.code} for '{url}'"
                raise SourceError(msg) from exc
        except OSError as exc:
            last_error = exc
            if attempt + 1 == retries:
                msg = f"Request failed for '{url}': {exc}"
                raise SourceError(msg) from exc
        time.sleep(RETRY_BACKOFF_SECONDS * (attempt + 1))
    msg = f"Request failed for '{url}': {last_error}"
    raise SourceError(msg)


def fetch_text(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: int = TIMEOUT_SECONDS,
    retries: int = DEFAULT_RETRIES,
) -> tuple[str, dict[str, str], str]:
    """Fetch ``url`` decoded as UTF-8 text."""
    body, resp_headers, final_url = fetch_bytes(
        url, headers=headers, timeout=timeout, retries=retries
    )
    return body.decode("utf-8", errors="replace"), resp_headers, final_url


def fetch_json(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: int = TIMEOUT_SECONDS,
    retries: int = DEFAULT_RETRIES,
) -> tuple[Any, dict[str, str]]:
    """Fetch and decode a JSON endpoint."""
    text, resp_headers, _ = fetch_text(
        url, headers=headers, timeout=timeout, retries=retries
    )
    try:
        return json.loads(text), resp_headers
    except json.JSONDecodeError as exc:
        msg = f"Invalid JSON from '{url}': {exc}"
        raise SourceError(msg) from exc


class BlockTextExtractor(HTMLParser):
    """Extract plain text from an HTML fragment, one line per block."""

    def __init__(self) -> None:
        """Initialise the fragment buffer."""
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._skip_depth = 0

    @override
    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        """Insert newlines for ``<br>`` and skip script/style blocks."""
        del attrs
        if tag in {"script", "style"}:
            self._skip_depth += 1
        elif tag == "br" and not self._skip_depth:
            self._parts.append("\n")

    @override
    def handle_endtag(self, tag: str) -> None:
        """End block elements with a newline."""
        if tag in {"script", "style"} and self._skip_depth:
            self._skip_depth -= 1
        elif tag in BLOCK_TAGS and not self._skip_depth:
            self._parts.append("\n")

    @override
    def handle_data(self, data: str) -> None:
        """Append visible character data."""
        if not self._skip_depth:
            self._parts.append(data)

    def get_text(self) -> str:
        """Return normalised lines joined with newlines."""
        raw = "".join(self._parts)
        lines: list[str] = []
        for line in raw.splitlines():
            cleaned = MULTI_SPACE_RE.sub(" ", line).strip()
            if cleaned:
                lines.append(cleaned)
        return "\n".join(lines)


def html_to_lines(fragment: str) -> str:
    """Convert an HTML fragment into clean plain-text lines."""
    parser = BlockTextExtractor()
    parser.feed(fragment)
    parser.close()
    return parser.get_text()
