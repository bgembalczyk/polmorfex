"""Functions of the ``source_input`` package."""

from typing import TYPE_CHECKING

from polmorfex.readers.lexical.source_input.source_input import SourceInput

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.core.source_flags import SourceFlag
    from polmorfex.readers.base import Parser


def split_input(
    source: SourceFlag,
    parser: Parser,
    packed: Path,
    chunks: int,
) -> list[SourceInput]:
    """Prefer an unpacked copy, which can be read in byte ranges."""
    return SourceInput.from_packed(source, parser, packed, chunks)
