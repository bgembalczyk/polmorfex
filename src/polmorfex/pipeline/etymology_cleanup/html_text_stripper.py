"""Strip HTML tags from text with stdlib HTMLParser."""

from html.parser import HTMLParser
from typing import override

from polmorfex.pipeline.etymology_cleanup.constants import (
    _WHITESPACE_RE,
)


class HtmlTextStripper(HTMLParser):
    """Extract plain text from HTML fragments via stdlib HTMLParser."""

    def __init__(self) -> None:
        """Initialize the stripper with an empty list of text parts."""
        super().__init__()
        self._parts: list[str] = []

    @override
    def handle_data(self, data: str) -> None:
        self._parts.append(data)

    def text(self) -> str:
        """Return joined plain text."""
        return "".join(self._parts)


def strip_html(text: str) -> str:
    """Strip HTML tags from ``text`` using stdlib ``HTMLParser``."""
    stripper = HtmlTextStripper()
    stripper.feed(text)
    stripper.close()
    return _WHITESPACE_RE.sub(" ", stripper.text()).strip()
