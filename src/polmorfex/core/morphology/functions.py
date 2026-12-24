"""Pure morph-cutting helpers."""

import unicodedata

from polmorfex.core.morphology.constants import (
    GLUED,
    INVISIBLE,
    TEMPLATE,
)


def clean(value: str) -> str:
    """Compose, drop invisible characters, collapse breaks and tabs."""
    if value.isalpha() and unicodedata.is_normalized("NFC", value):
        return value
    if value.isascii():
        return " ".join(value.split())
    text = (
        value
        if unicodedata.is_normalized("NFC", value)
        else unicodedata.normalize("NFC", value)
    )
    return " ".join(INVISIBLE.sub("", text).split())


def clean_word(value: str) -> str:
    """Clean a word and cut what a source glued to its end."""
    if value.isalpha() and unicodedata.is_normalized("NFC", value):
        return value
    return clean(value).partition(TEMPLATE)[0].rstrip(GLUED)


def canonical_word(value: str) -> str:
    """Return the one key of a word in every table, or nothing.

    The key is the cleaned, lowercase, composed (NFC) form. It is empty
    if the value holds no letter. Joiners of the later tables stay in
    the key; Stage 01 removes those words as ``reserved_character``.
    """
    if (
        value.isalpha()
        and value.islower()
        and unicodedata.is_normalized("NFC", value)
    ):
        return value
    word = clean_word(value)
    if not is_word(word):
        return ""
    # Lowering can decompose a letter (``İ``), so compose again.
    return unicodedata.normalize("NFC", word.lower())


def is_word(token: str) -> bool:
    """Return True if ``token`` has at least one alphabetic char."""
    return any(ch.isalpha() for ch in token)


def lcp_len(left: str, right: str) -> int:
    """Return the length of the longest common prefix."""
    limit = min(len(left), len(right))
    index = 0
    while index < limit and left[index] == right[index]:
        index += 1
    return index
