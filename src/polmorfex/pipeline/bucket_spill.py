"""Shared bucketed spill/merge helpers for Stage 01 and Stage 02."""

import gc
import pickle
import zlib
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from pyarrow import feather

from polmorfex.pipeline.constants import PART_SEPARATOR

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from pathlib import Path

    import pyarrow as pa

BUCKETS = 64


def bucket_of(word: str) -> int:
    """Return the deterministic bucket index for ``word``."""
    return zlib.crc32(word.encode("utf-8")) % BUCKETS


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


def write_bucket_tables(
    directory: Path,
    name: str,
    tables: Sequence[pa.Table],
) -> None:
    """Write one non-empty Arrow IPC (LZ4) file per bucket."""
    for bucket, table in enumerate(tables):
        if table.num_rows == 0:
            continue
        path = directory / f"{bucket:02}-{name}.feather"
        feather.write_feather(table, path, compression="lz4")


def iter_bucket_tables(
    directory: Path,
    bucket: int,
) -> Iterator[tuple[str, pa.Table]]:
    """Yield ``(source_id, table)`` for ``bucket`` and unlink each."""
    for path in sorted(directory.glob(f"{bucket:02}-*.feather")):
        source_id = path.stem.split("-", 2)[2]
        table = feather.read_table(path)
        path.unlink()
        yield source_id, table


def read_part_rows(part: Path) -> Iterator[list[str]]:
    """Yield the split lines of one merged bucket part file."""
    with part.open(encoding="utf-8", newline="\n") as handle:
        for line in handle:
            yield line.rstrip("\n").split(PART_SEPARATOR)
