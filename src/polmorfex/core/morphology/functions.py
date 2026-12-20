"""Pure morph-cutting helpers."""

import unicodedata
from collections import defaultdict
from itertools import pairwise
from typing import TYPE_CHECKING

from polmorfex.core.morphology.constants import (
    GLUED,
    INVISIBLE,
    MORPH_SEPARATOR,
    TEMPLATE,
)
from polmorfex.core.morphology.split_reason import SplitReason

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from polmorfex.core.types import Pair, Split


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


def split_suffix(word: str, base: str, suffix: str) -> Split | SplitReason:
    """Split ``word = stem + suffix`` when ``base`` starts with stem."""
    stem = word.removesuffix(suffix)
    if stem == word or not stem:
        return SplitReason.AFFIX_NOT_IN_WORD
    if not base.startswith(stem):
        return SplitReason.STEM_MISMATCH
    return len(stem), len(stem)


def split_prefix(word: str, base: str, prefix: str) -> Split | SplitReason:
    """Split ``word = prefix + base``, with the base unchanged."""
    if word == prefix or not word.startswith(prefix):
        return SplitReason.AFFIX_NOT_IN_WORD
    if word != prefix + base:
        return SplitReason.PREFIX_MISMATCH
    return len(prefix), len(base)


def cut_positions(morphs: str) -> set[int]:
    """Return the offsets at which a ``+``-joined split is cut."""
    positions: set[int] = set()
    cursor = 0
    for part in morphs.split(MORPH_SEPARATOR)[:-1]:
        cursor += len(part)
        positions.add(cursor)
    return positions


def render_cuts(word: str, cuts: Iterable[int]) -> str:
    """Render ``word`` cut at every position in ``cuts`` inside it."""
    inner = sorted({cut for cut in cuts if 0 < cut < len(word)})
    bounds = [0, *inner, len(word)]
    return MORPH_SEPARATOR.join(
        word[start:end] for start, end in pairwise(bounds)
    )


def join_morphs(parts: Iterable[str]) -> str:
    """Join the non-empty ``parts`` with the morph separator."""
    return MORPH_SEPARATOR.join(part for part in parts if part)


def group_pairs_by_word[V](
    pairs: Mapping[Pair, V],
) -> defaultdict[str, list[tuple[Pair, V]]]:
    """Group ``(word, lemma) -> value`` items by their word."""
    by_word: defaultdict[str, list[tuple[Pair, V]]] = defaultdict(list)
    for pair, value in pairs.items():
        by_word[pair[0]].append((pair, value))
    return by_word
