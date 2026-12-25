"""Normalize native Stage 00b word records."""

from polmorfex.pipeline.normalized_words.normalized import Normalized
from polmorfex.pipeline.normalized_words.registry import ADAPTERS

__all__ = [
    "ADAPTERS",
    "Normalized",
]
