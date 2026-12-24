"""Counts of entries whose keys start with a given prefix."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections import Counter


def counts_with_prefix(counts: Counter[str], prefix: str) -> dict[str, int]:
    """Return the counts whose key has ``prefix``, without it."""
    return {
        key.removeprefix(prefix): value
        for key, value in sorted(counts.items())
        if key.startswith(prefix)
    }
