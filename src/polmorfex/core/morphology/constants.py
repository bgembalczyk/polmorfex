"""Polish morphology constants."""

import re

MORPH_SEPARATOR = "+"
# Soft hyphens and zero-width characters make look-alike duplicates.
INVISIBLE = re.compile("[\u00ad\u200b-\u200f\ufe0f]")
# What a source glues to the end of a word, and a template it leaves.
GLUED = '?!…:;,)]}/("'
TEMPLATE = "{{"
# Joiners of the later tables (morphs, lists); no word may hold them.
RESERVED = frozenset({MORPH_SEPARATOR, "|"})

__all__ = [
    "GLUED",
    "INVISIBLE",
    "MORPH_SEPARATOR",
    "RESERVED",
    "TEMPLATE",
]
