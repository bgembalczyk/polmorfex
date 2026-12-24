"""Shared HTTP and HTML parsing helpers for local web fetchers."""

import html
import json
import re
import time
import urllib.error
import urllib.request
from typing import Any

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
# The attributes of a tag; a quoted value may contain ``>``.
TAG_BODY = r"""(?:[^>"']|"[^"]*"|'[^']*')*"""
# Comments, ``script`` and ``style`` blocks, and single tags.
MARKUP_RE = re.compile(
    r"<!--.*?(?:-->|\Z)"
    rf"|<(script|style)\b{TAG_BODY}>.*?(?:</\1\s*>|\Z)"
    rf"|(?P<br><br(?![\w-]){TAG_BODY}>)"
    rf"|</(?P<end>[a-z][\w-]*){TAG_BODY}>"
    rf"|<[a-z!?/]{TAG_BODY}>",
    re.IGNORECASE | re.DOTALL,
)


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
    return body.decode(errors="replace"), resp_headers, final_url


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


def html_to_lines(fragment: str) -> str:
    """Convert an HTML fragment into plain text, one line per block."""

    def line_break(match: re.Match[str]) -> str:
        """Return the text that stands for one piece of markup."""
        tag = match["end"]
        ends_block = tag is not None and tag.lower() in BLOCK_TAGS
        return "\n" if match["br"] or ends_block else ""

    raw = html.unescape(MARKUP_RE.sub(line_break, fragment))
    lines = (MULTI_SPACE_RE.sub(" ", line).strip() for line in raw.split("\n"))
    return "\n".join(line for line in lines if line)
