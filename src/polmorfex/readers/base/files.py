"""Helpers for reading source files and chunking them bytewise."""

import gzip
from typing import TYPE_CHECKING

from polmorfex.readers.base.constants import MIN_PARALLEL_BYTES

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from polmorfex.sources import SourceManifest

__all__ = ["declared_files", "lines", "split_byte_ranges"]


def lines(path: Path, span: tuple[int, int] | None) -> Iterator[str]:
    """Yield lines split on newlines only (U+2028 stays in the line)."""
    if span is None:
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rb") as handle:
            for raw in handle:
                yield raw.decode().rstrip("\r\n")
        return
    start, end = span
    with path.open("rb") as handle:
        handle.seek(start)
        while handle.tell() < end:
            yield handle.readline().decode().rstrip("\r\n")


def split_byte_ranges(
    file_path: Path,
    start_offset: int,
    num_chunks: int,
) -> list[tuple[int, int]]:
    """Split ``file_path`` into newline-aligned byte ranges."""
    file_size = file_path.stat().st_size
    if file_size <= start_offset:
        return []
    span = file_size - start_offset
    if num_chunks <= 1 or span < MIN_PARALLEL_BYTES:
        return [(start_offset, file_size)]

    step = max(1, span // num_chunks)
    ranges: list[tuple[int, int]] = []
    with file_path.open("rb") as handle:
        cursor = start_offset
        while cursor < file_size:
            target_end = min(file_size, cursor + step)
            if target_end < file_size:
                handle.seek(target_end)
                handle.readline()
                end = handle.tell()
            else:
                end = file_size
            if end > cursor:
                ranges.append((cursor, end))
            cursor = end
    return ranges


def declared_files(
    manifest: SourceManifest,
    downloads_dir: Path,
    suffix: str,
) -> list[Path]:
    """Resolve the manifest's files whose name ends with ``suffix``."""
    return manifest.declared_files(downloads_dir, suffix)
