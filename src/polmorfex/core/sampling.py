"""Stable canary sampling by content hash."""

import hashlib

ITEM_SELECTION_FMT = "blake2b({item}.lower()) % {modulus} == 0"
PAIR_SELECTION_FMT = "blake2b(word + tab + base_lemma) % {} == 0"


def in_canary_sample(item: str, modulus: int) -> bool:
    """Return True if ``item`` belongs to the stable canary sample.

    Selection depends only on ``item.lower()`` and ``modulus`` so the
    sampled key set never shifts when sources or filters change.
    """
    if modulus <= 1:
        return True
    digest = hashlib.blake2b(
        item.lower().encode("utf-8"),
        digest_size=8,
    ).digest()
    return int.from_bytes(digest, "big") % modulus == 0


def in_pair_sample(word: str, base_lemma: str, modulus: int) -> bool:
    """Return True if ``(word, base_lemma)`` is in the canary sample."""
    return in_canary_sample(f"{word}\t{base_lemma}", modulus)
