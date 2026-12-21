"""Unit tests for shared bucket spill/merge helpers (AUD-19)."""

import gc
from typing import TYPE_CHECKING

import pytest

from polmorfex.pipeline.bucket_spill import (
    BUCKETS,
    bucket_of,
    gc_disabled,
    iter_bucket_payloads,
    read_part_rows,
    spill_name,
    write_bucket_payloads,
)
from polmorfex.pipeline.constants import PART_SEPARATOR

if TYPE_CHECKING:
    from pathlib import Path


def test_bucket_of_is_deterministic_and_in_range() -> None:
    """Bucket index is deterministic and within ``[0, BUCKETS)``."""
    idx = bucket_of("kot")
    assert 0 <= idx < BUCKETS
    assert bucket_of("kot") == idx


def test_write_and_iter_bucket_payloads_unlinks_files(tmp_path: Path) -> None:
    """Payloads round-trip per bucket and unlink spilled files."""
    name = spill_name(1, 0, "sgjp")
    payloads = [f"data-{i}" for i in range(BUCKETS)]
    write_bucket_payloads(tmp_path, name, payloads)
    assert len(list(tmp_path.glob("*.pkl"))) == BUCKETS

    items = list(iter_bucket_payloads(tmp_path, 3))
    assert items == [("sgjp", "data-3")]
    assert not (tmp_path / f"03-{name}.pkl").exists()


def test_gc_disabled_restores_gc_on_error() -> None:
    """``gc_disabled`` re-enables GC even when the body raises."""
    assert gc.isenabled()

    def _raise_inside() -> None:
        with gc_disabled():
            assert not gc.isenabled()
            msg = "boom"
            raise RuntimeError(msg)

    with pytest.raises(RuntimeError, match="boom"):
        _raise_inside()
    assert gc.isenabled()


def test_read_part_rows_splits_on_part_separator(tmp_path: Path) -> None:
    """Part files split cleanly on ``PART_SEPARATOR``."""
    part = tmp_path / "00.tsv"
    part.write_text(
        f"a\tb{PART_SEPARATOR}c\nd\te{PART_SEPARATOR}\n",
        encoding="utf-8",
    )
    assert list(read_part_rows(part)) == [["a\tb", "c"], ["d\te", ""]]
