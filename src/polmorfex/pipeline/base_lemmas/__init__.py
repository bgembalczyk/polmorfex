"""Collect the base lemmas from the stage 01 word list."""

from polmorfex.pipeline.base_lemmas.functions import (
    collect_base_lemmas,
)
from polmorfex.pipeline.base_lemmas.options import (
    BaseLemmasOptions,
)
from polmorfex.pipeline.base_lemmas.result import (
    BaseLemmasResult,
)

__all__ = [
    "BaseLemmasOptions",
    "BaseLemmasResult",
    "collect_base_lemmas",
]
