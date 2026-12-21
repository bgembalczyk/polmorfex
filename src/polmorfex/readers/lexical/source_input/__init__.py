"""Splitting source files into per-worker input slices."""

from polmorfex.readers.lexical.source_input.functions import (
    SourceInput,
    split_input,
    split_zip_members,
)

__all__ = [
    "SourceInput",
    "split_input",
    "split_zip_members",
]
