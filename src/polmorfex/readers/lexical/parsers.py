"""Registry dicts mapping parsers to their lexical extras."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from polmorfex.readers.base import Parser, RichParser

__all__ = ["DATA_OFFSETS", "RICH_PARSERS"]

RICH_PARSERS: dict[Parser, RichParser] = {}

# Maps a parser to a function returning the byte offset of the start of
# its data within a plain file; parsers absent from the dict start at 0.
DATA_OFFSETS: dict[Parser, Callable[[Path], int]] = {}
