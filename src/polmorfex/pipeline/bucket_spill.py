"""Shared bucketed spill/merge helpers for Stage 01 and Stage 02."""

import gc
import pickle
import zlib
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.constants import BUCKETS, PART_SEPARATOR

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from pathlib import Path


def bucket_of(word: str) -> int:
    """Return the deterministic bucket index for ``word``."""
    return zlib.crc32(word.encode()) % BUCKETS


def spill_name(number: int, flushed: int, source_id: str) -> str:
    """Build the canonical spill filename suffix for a worker flush."""
    return f"{number:04}.{flushed}-{source_id}"


@contextmanager
def gc_disabled() -> Iterator[None]:
    """Temporarily disable cyclic GC during heavy bucket loops."""
    was_enabled = gc.isenabled()
    gc.disable()
    try:
        yield
    finally:
        if was_enabled:
            gc.enable()


def write_bucket_payloads(
    directory: Path,
    name: str,
    payloads: Sequence[Any],
) -> None:
    """Pickle one payload per bucket into ``directory``."""
    for bucket, payload in enumerate(payloads):
        path = directory / f"{bucket:02}-{name}.pkl"
        with path.open("wb") as handle:
            pickle.dump(payload, handle)


def iter_bucket_payloads(
    directory: Path,
    bucket: int,
) -> Iterator[tuple[str, Any]]:
    """Yield ``(source_id, payload)`` for ``bucket`` and unlink each."""
    for path in sorted(directory.glob(f"{bucket:02}-*.pkl")):
        source_id = path.stem.split("-", 2)[2]
        # Written by this run into its own temporary directory.
        with path.open("rb") as handle:
            payload = pickle.load(handle)  # noqa: S301
        path.unlink()
        yield source_id, payload


def read_part_rows(part: Path) -> Iterator[list[str]]:
    """Yield the split lines of one merged bucket part file."""
    with part.open(encoding="utf-8", newline="\n") as handle:
        for line in handle:
            yield line.rstrip("\n").split(PART_SEPARATOR)
