"""Pure morph-cutting helpers."""

from collections import defaultdict
from itertools import pairwise
from typing import TYPE_CHECKING

from polmorfex.core.morphology.constants import MORPH_SEPARATOR
from polmorfex.core.morphology.split_reason import SplitReason

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from polmorfex.core.morphology.constants import Pair, Split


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
