"""Helpers for picking interfix chains in ``compound_detection``.

Leaf module without intra-package imports, so ``dataclasses.py`` and
``functions.py`` can use it without creating cycles.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.pipeline.types import Chain


def pick_longer(best: Chain | None, candidate: Chain) -> Chain:
    """Return the longer chain; ``best`` wins a tie."""
    if best is None or candidate[1] - candidate[0] > best[1] - best[0]:
        return candidate
    return best
