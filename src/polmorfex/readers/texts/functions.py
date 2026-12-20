"""Helper functions for the texts readers."""

import html
import re
from typing import TYPE_CHECKING

from polmorfex.readers.base.functions import tokens

if TYPE_CHECKING:
    from collections.abc import Iterator

    from polmorfex.readers.base.entry import Entry


def wordpress_tokens(body: str) -> Iterator[Entry]:
    """Tokenize rendered WordPress HTML, preserving inline fragments."""
    body = re.sub(r"</?(?:a|em|i|span|strong)\b[^>]*>", "", body)
    yield from tokens(html.unescape(re.sub(r"<[^>]+>", " ", body)))
