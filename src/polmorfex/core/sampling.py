"""Stable canary sampling by content hash."""

import hashlib


def in_canary_sample(word: str, modulus: int) -> bool:
    """Return True if ``word`` belongs to the stable canary sample.

    Selection depends only on ``word.lower()`` and ``modulus``, so the
    sampled words never shift when sources or filters change. Every
    stage selects its rows by the word of the row (a morph in the
    tables of morphs) with the same ``SAMPLE_MODULUS``; the rows of one
    word are then in the sample of each stage that has them.
    """
    if modulus <= 1:
        return True
    digest = hashlib.blake2b(
        word.lower().encode("utf-8"),
        digest_size=8,
    ).digest()
    return int.from_bytes(digest, "big") % modulus == 0
