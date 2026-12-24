"""Splitting source files into per-worker input slices."""

from polmorfex.readers.lexical.source_input.functions import (
    split_input,
    split_zip_members,
)
from polmorfex.readers.lexical.source_input.source_input import SourceInput

__all__ = [
    "SourceInput",
    "split_input",
    "split_zip_members",
]
