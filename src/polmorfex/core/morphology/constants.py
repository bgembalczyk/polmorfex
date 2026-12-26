"""Polish morphology constants."""

MORPH_SEPARATOR = "+"
# Joiners of the later tables (morphs, lists); no word may hold them.
RESERVED = frozenset({MORPH_SEPARATOR, "|"})

__all__ = [
    "MORPH_SEPARATOR",
    "RESERVED",
]
