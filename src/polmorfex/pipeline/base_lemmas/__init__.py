"""Collect the base lemmas from the stage 01 word list."""

from polmorfex.pipeline.base_lemmas.dataclasses import (
    BaseLemmasOptions,
    BaseLemmasResult,
)
from polmorfex.pipeline.base_lemmas.functions import (
    collect_base_lemmas,
)

__all__ = [
    "BaseLemmasOptions",
    "BaseLemmasResult",
    "collect_base_lemmas",
]
