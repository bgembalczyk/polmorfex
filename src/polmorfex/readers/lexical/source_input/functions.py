"""Functions of the ``source_input`` package."""

import zipfile
from typing import TYPE_CHECKING

from polmorfex.readers.base import (
    Parser,
    find_tab_data_offset,
    split_byte_ranges,
)
from polmorfex.readers.lexical.constants import KORBA_MORPH_SUFFIX
from polmorfex.readers.lexical.parsers import parse_tab
from polmorfex.readers.lexical.source_input.source_input import SourceInput

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.core.source_flags import SourceFlag


def split_input(
    source: SourceFlag,
    parser: Parser,
    packed: Path,
    chunks: int,
) -> list[SourceInput]:
    """Prefer an unpacked copy, which can be read in byte ranges."""
    plain = packed.with_suffix("")
    if plain.is_file():
        start = find_tab_data_offset(plain) if parser is parse_tab else 0
        return [
            SourceInput(source, parser, plain, span)
            for span in split_byte_ranges(plain, start, chunks)
        ]
    if packed.is_file():
        return [SourceInput(source, parser, packed)]
    msg = f"Neither {plain} nor {packed} exists"
    raise FileNotFoundError(msg)


def split_zip_members(
    source: SourceFlag,
    parser: Parser,
    archive_path: Path,
    chunks: int,
) -> list[SourceInput]:
    """Split KORBA morphosyntax XML members into round-robin chunks."""
    if not archive_path.is_file():
        msg = f"Archive {archive_path} does not exist"
        raise FileNotFoundError(msg)
    with zipfile.ZipFile(archive_path) as archive:
        members = sorted(
            name
            for name in archive.namelist()
            if name.endswith(KORBA_MORPH_SUFFIX)
        )
    if not members:
        msg = f"No {KORBA_MORPH_SUFFIX} files found in {archive_path}"
        raise ValueError(msg)
    bucket_count = max(1, min(chunks, len(members)))
    # Round-robin distributes large and small XML files evenly.
    buckets = [tuple(members[i::bucket_count]) for i in range(bucket_count)]
    return [
        SourceInput(source, parser, archive_path, members=bucket)
        for bucket in buckets
    ]
