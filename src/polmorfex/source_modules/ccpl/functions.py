"""Helper functions of ``ccpl``."""

import html
import re
from typing import TYPE_CHECKING
from xml.etree.ElementTree import Element, ParseError

from defusedxml import ElementTree as DefusedET

from polmorfex.readers.base import Entry

if TYPE_CHECKING:
    from collections.abc import Iterator


def ccl_token(token: Element) -> Entry:
    """Convert one CCL ``<tok>`` element into an ``Entry``."""
    lex = token.find("lex[@disamb='1']")
    lex = token.find("lex") if lex is None else lex
    lemma = "" if lex is None else lex.findtext("base", "")
    tag = "" if lex is None else lex.findtext("ctag", "")
    return Entry(token.findtext("orth", ""), lemma, tag, token=True)


def ccl_document(xml: bytes) -> Iterator[Entry]:
    """Parse one CCL XML document, falling back to regex on errors."""
    try:
        # Archive integrity is verified by SHA-256.
        root = DefusedET.fromstring(xml)
    except ParseError:
        # A few hand-edited documents are broken: keep their words.
        for orth in re.findall(r"<orth>([^<]*)</orth>", xml.decode()):
            yield Entry(html.unescape(orth), token=True)
    else:
        yield from map(ccl_token, root.iter("tok"))
