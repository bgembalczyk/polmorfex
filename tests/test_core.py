"""Tests for shared core readers, I/O, morphology, and source flags."""

import json
from contextlib import ExitStack
from typing import TYPE_CHECKING

import pyarrow as pa
import pytest

from polmorfex.core.constants import (
    FULL_SAMPLE_LIMIT,
    MAX_SAMPLE_BYTES,
    MAX_SAMPLE_ROWS,
    MIN_SAMPLE_ROWS,
)
from polmorfex.core.io import (
    SampledTsvWriter,
    str_column,
)
from polmorfex.core.io.sampled_jsonl_writer import SampledJsonlWriter

if TYPE_CHECKING:
    from pathlib import Path

from tests.helpers import (
    EXPECTED_SAMPLE_ROWS,
    sample_after,
    sample_words,
)


def test_morphology_and_io_helpers(tmp_path: Path) -> None:
    """Verify prefix length and sampled TSV helpers."""
    out = tmp_path / "out"
    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (out / "items.tsv", out / "sample_items.tsv"),
            ["word", "morphs"],
        )
        writer.write_public(
            ("kot", "kot"), ["kot", "kot", "sgjp"], sampled=False
        )
        writer.write_public(("pies", "pies"), None, sampled=True)

    summary = writer.summary(out)
    sample_info = summary["sample_file"]
    assert isinstance(sample_info, dict)
    assert summary["rows"] == len(("kot", "pies"))
    assert sample_info == {
        "path": "sample_items.tsv",
        "storage": "git",
        "rows": EXPECTED_SAMPLE_ROWS,
        "bytes": (out / "sample_items.tsv").stat().st_size,
        "columns": ["word", "morphs", "sources"],
    }


def test_typed_column_readers() -> None:
    """The column helper reads values from tables and batches."""
    table = pa.table(
        {"word": ["kot", "pies"], "flag": [True, False], "count": [1, 2]}
    )
    assert str_column(table, "word") == ["kot", "pies"]
    batch = pa.RecordBatch.from_pydict({"word": ["kot"]})
    assert str_column(batch, "word") == ["kot"]


@pytest.mark.parametrize(
    ("rows", "expected"), [(1000, 1000), (1001, MIN_SAMPLE_ROWS)]
)
def test_sample_keeps_every_row_up_to_the_limit(
    tmp_path: Path, rows: int, expected: int
) -> None:
    """Small tables are sampled whole, larger ones by hash and floor."""
    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (tmp_path / "t.tsv", tmp_path / "sample_t.tsv"),
            ["word"],
        )
        for i in range(rows):
            writer.write_public((str(i),), [str(i), "sgjp"], sampled=False)
    assert writer.sample_rows == expected


def test_sample_is_capped_and_independent_of_row_order(
    tmp_path: Path,
) -> None:
    """A large sample is cut by key hash, whatever the row order."""
    rows = list(range(5000))
    forward = sample_words(tmp_path / "a", rows)
    backward = sample_words(tmp_path / "b", rows[::-1])
    assert MAX_SAMPLE_ROWS // 2 < len(forward) <= MAX_SAMPLE_ROWS
    assert set(forward) == set(backward)


def test_sample_is_capped_in_bytes(tmp_path: Path) -> None:
    """Wide rows are cut by key hash until the sample fits in bytes."""
    wide = "x" * 2000
    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (tmp_path / "t.tsv", tmp_path / "sample_t.tsv"),
            ["word", "text"],
        )
        for i in range(900):
            writer.write_public(
                (f"w{i}", wide), [f"w{i}", wide, "sgjp"], sampled=True
            )
    assert 0 < writer.sample_rows < MAX_SAMPLE_ROWS
    assert (tmp_path / "sample_t.tsv").stat().st_size <= MAX_SAMPLE_BYTES


def test_jsonl_sample_is_indented_and_capped_in_bytes(
    tmp_path: Path,
) -> None:
    """The full file stays compact; the sample is indented and fits."""
    count = 900
    with ExitStack() as stack:
        writer = SampledJsonlWriter(
            stack,
            (tmp_path / "t.jsonl", tmp_path / "sample_t.jsonl"),
            ["word", "nested", "dataset"],
        )
        for i in range(count):
            record = {
                "word": f"w{i}",
                "nested": {"a": ["x" * 1000]},
                "dataset": "d",
            }
            writer.write(record, public=True, sampled=True)
    sample = (tmp_path / "sample_t.jsonl").read_text(encoding="utf-8")
    assert '  "word": "w' in sample
    assert '    "a": [\n' in sample
    assert len(sample.encode()) <= MAX_SAMPLE_BYTES
    assert 0 < writer.sample_rows < count
    assert writer.sample_rows == sample.count('"dataset"')
    full = (tmp_path / "t.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(full) == count
    assert json.loads(full[0])["word"] == "w0"


def test_short_sample_of_a_large_table_is_topped_up(tmp_path: Path) -> None:
    """A table just over the limit still shows a hundred stable rows."""
    rows = list(range(FULL_SAMPLE_LIMIT + 500))
    count, words = sample_after(tmp_path / "a", rows)
    again_count, again = sample_after(tmp_path / "b", rows[::-1])
    assert count == again_count == MIN_SAMPLE_ROWS
    assert words == again
    small, _ = sample_after(tmp_path / "c", rows[:FULL_SAMPLE_LIMIT])
    assert small == FULL_SAMPLE_LIMIT


def test_sample_of_a_few_frequent_keys_keeps_a_hundred_rows(
    tmp_path: Path,
) -> None:
    """Cutting whole keys must not empty a table of repeated words."""
    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (tmp_path / "t.tsv", tmp_path / "sample_t.tsv"),
            ["word", "n"],
        )
        for i in range(6000):
            writer.write_public(
                (f"w{i % 3}", str(i)),
                [f"w{i % 3}", str(i), "sgjp"],
                sampled=True,
            )
    assert MIN_SAMPLE_ROWS <= writer.sample_rows <= MAX_SAMPLE_ROWS


def test_sample_without_rows_keeps_no_sample_file(tmp_path: Path) -> None:
    """A source with no public rows leaves no sample file or entry."""
    sample = tmp_path / "sample_t.tsv"
    sample.write_text("stara zawartość\n", encoding="utf-8")
    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (tmp_path / "t.tsv", sample),
            ["word", "morphs"],
        )
        writer.write_public(("kot", "kot"), None, sampled=False)
    assert not sample.exists()
    assert writer.sample_rows == 0
    assert writer.sample_summary(tmp_path) is None
    writer.keep_columns(["word"])
    assert "sample_file" not in writer.summary(tmp_path)


def test_jsonl_sample_without_rows_keeps_no_sample_file(
    tmp_path: Path,
) -> None:
    """An empty JSONL source also leaves no sample file or entry."""
    with ExitStack() as stack:
        writer = SampledJsonlWriter(
            stack,
            (tmp_path / "t.jsonl", tmp_path / "sample_t.jsonl"),
            ["word", "dataset"],
        )
        writer.write(
            {"word": "kot", "dataset": "d"}, public=False, sampled=False
        )
    assert not (tmp_path / "sample_t.jsonl").exists()
    assert writer.sample_summary(tmp_path) is None
    assert "sample_file" not in writer.summary(tmp_path)


def test_summary_bytes_match_disk(tmp_path: Path) -> None:
    """Summary sizes match the files on disk."""
    full = tmp_path / "words.tsv"
    sample = tmp_path / "sample_words.tsv"
    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (full, sample),
            ["word", "note"],
        )
        for word in ("zażółć", "gęślą", "jaźń"):
            writer.write_public(
                (word, "ok"), [word, "ok", "sgjp"], sampled=True
            )
    summary = writer.summary(tmp_path)
    assert summary["bytes"] == full.stat().st_size
    sample_info = summary["sample_file"]
    assert isinstance(sample_info, dict)
    assert sample_info["bytes"] == sample.stat().st_size
