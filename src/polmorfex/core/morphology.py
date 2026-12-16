"""Polish morphology constants and pure morph-cutting helpers."""

from collections import defaultdict
from enum import StrEnum
from itertools import pairwise
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

type Pair = tuple[str, str]
# Cut positions in the word and in its base lemma. A position equal to
# the length of the string means no cut there.
type Split = tuple[int, int]

POLISH_VOWELS = frozenset("aąeęioóuy")
MORPH_SEPARATOR = "+"
EMPTY_CELL = "-"
ZERO_ENDING = "0"
# The Polish interfixes; ``0`` is the empty one.
INTERFIXES = ("o", "i", "y", "u", "0")
O_INTERFIX = "o"
ORTHO_SEPARATORS = ("-", "'", "\u2019")
ADVERB_SUFFIXES = ("ie", "o")


class SplitReason(StrEnum):
    """Why a pair could not be split."""

    STEM_MISMATCH = "stem_mismatch"
    PREFIX_MISMATCH = "prefix_mismatch"
    AFFIX_NOT_IN_WORD = "affix_not_in_word"
    PLUS_IN_WORD = "plus_in_word"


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
