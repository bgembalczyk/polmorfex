"""Helper functions of ``ccpl``."""

from typing import TYPE_CHECKING

from polmorfex.readers.base import Entry

if TYPE_CHECKING:
    from xml.etree.ElementTree import Element


def ccl_token(token: Element) -> Entry:
    """Convert one CCL ``<tok>`` element into an ``Entry``."""
    lex = token.find("lex[@disamb='1']")
    lex = token.find("lex") if lex is None else lex
    lemma = "" if lex is None else lex.findtext("base", "")
    tag = "" if lex is None else lex.findtext("ctag", "")
    return Entry(token.findtext("orth", ""), lemma, tag, token=True)
