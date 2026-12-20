"""Tests for shared core readers, I/O, morphology, and source flags."""

import json
from contextlib import ExitStack
from typing import TYPE_CHECKING

import pytest

from polmorfex.core.constants import (
    FULL_SAMPLE_LIMIT,
    MAX_SAMPLE_BYTES,
    MAX_SAMPLE_ROWS,
    MIN_SAMPLE_ROWS,
)
from polmorfex.core.io import (
    SampledTsvWriter,
    TsvSampling,
    load_lemma_masks,
    read_column_set,
    read_key_value_map,
    write_tsv_summary,
)
from polmorfex.core.io.sampled_jsonl_writer import SampledJsonlWriter
from polmorfex.core.morphology import (
    cut_positions,
    join_morphs,
    lcp_len,
)
from polmorfex.core.source_flags import (
    INFLECTION_SOURCES,
    LEMMA_SOURCES,
    SourceFlag,
    format_short_sources,
    format_sources,
    mask_from_csv,
    mask_from_flags,
)
from polmorfex.pipeline.relation_partition import partition_word_relations
from polmorfex.readers import SourceInput, parse_nkjp, parse_tab

if TYPE_CHECKING:
    from pathlib import Path

EXPECTED_LCP = 3
EXPECTED_SAMPLE_ROWS = 1


def test_plain_jsonl_keeps_unicode_line_separator(tmp_path: Path) -> None:
    """U+2028 inside a JSON string does not split the record."""
    path = tmp_path / "data.jsonl"
    record = {"tokens": ["a\u2028b"], "lemmas": ["x"]}
    line = json.dumps(record, ensure_ascii=False) + "\r\n"
    path.write_bytes(line.encode())
    source = SourceInput(
        SourceFlag.NKJP1M, parse_nkjp, path, (0, path.stat().st_size)
    )

    assert list(source.records()) == [("a\u2028b", ["x"])]


@pytest.mark.parametrize(
    "content",
    ["x\ty\nfoo\t1\n", "lemma\tin_sgjp\nfoo\n"],
)
def test_load_lemma_masks_rejects_malformed_file(
    content: str,
    tmp_path: Path,
) -> None:
    """A wrong header or short row is an error, not empty masks."""
    path = tmp_path / "lemmas.tsv"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ValueError, match=r"lemmas\.tsv"):
        load_lemma_masks(path)


def test_broken_source_row_names_the_file(tmp_path: Path) -> None:
    """A row without enough columns reports which file is broken."""
    path = tmp_path / "broken.tab"
    path.write_text("onlyform\n", encoding="utf-8")
    source = SourceInput(SourceFlag.SGJP, parse_tab, path)

    with pytest.raises(ValueError, match=r"broken\.tab"):
        list(source.records())


def test_identity_pair_does_not_make_word_ambiguous() -> None:
    """Only non-identity pairs count towards multi-lemma deferral."""
    pairs = {("rad", "rad"): 4, ("rad", "rada"): 4}

    part = partition_word_relations(pairs, {})

    assert part.inflections == {("rad", "rada"): 4}
    assert part.identity_forms == {"rad": 4}
    assert not part.deferred_multi_lemma_infl


def test_source_flags_formatting_and_parsing() -> None:
    """Round-trip source masks via flags, CSV, and formatters."""
    mask = mask_from_flags(("0", "1", "1", "0", "1", "0"), LEMMA_SOURCES)
    assert mask == (
        SourceFlag.UNISEGMENTS_METAMORPHOSIS
        | SourceFlag.SGJP
        | SourceFlag.NKJP1M
    )
    assert format_sources(mask) == "nkjp1m,sgjp,unisegments_metamorphosis"
    assert format_short_sources(mask) == "metamorphosis,nkjp1m,sgjp"
    assert format_sources(0) == ""
    assert format_short_sources(0) == "-"
    assert mask_from_csv("metamorphosis, sgjp") == (
        SourceFlag.UNISEGMENTS_METAMORPHOSIS | SourceFlag.SGJP
    )
    assert mask_from_flags(("1", "0", "1", "0", "1"), INFLECTION_SOURCES) == (
        SourceFlag.UNISEGMENTS_METAMORPHOSIS
        | SourceFlag.POLIMORF
        | SourceFlag.KORBA
    )


def test_morphology_and_io_helpers(tmp_path: Path) -> None:
    """Verify cut-offset, morph-joining, and sampled TSV helpers."""
    assert lcp_len("kotek", "kotka") == EXPECTED_LCP
    assert cut_positions("nie+kot+a") == {3, 6}
    assert join_morphs(("nie", "", "kot", "a")) == "nie+kot+a"

    out = tmp_path / "out"
    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (out / "items.tsv", out / "sample_items.tsv"),
            ["word", "morphs"],
            public_sources=SourceFlag.SGJP,
        )
        writer.write(("kot", "kot"), sampled=False, sources=SourceFlag.SGJP)
        writer.write(
            ("pies", "pies"), sampled=True, sources=SourceFlag.POLISH_WFN
        )

    summary = writer.summary(out)
    sample_info = summary["sample_file"]
    assert isinstance(sample_info, dict)
    assert summary["rows"] == len(("kot", "pies"))
    assert sample_info == {
        "path": "sample_items.tsv",
        "storage": "git",
        "rows": EXPECTED_SAMPLE_ROWS,
        "sha256": sample_info["sha256"],
        "bytes": (out / "sample_items.tsv").stat().st_size,
        "columns": ["word", "morphs", "sources"],
    }
    assert read_key_value_map(out / "sample_items.tsv", "word", "sources") == {
        "kot": "sgjp",
    }
    assert read_column_set(out / "items.tsv", "word") == {"kot", "pies"}
    assert read_key_value_map(out / "items.tsv", "word", "morphs") == {
        "kot": "kot",
        "pies": "pies",
    }
    plain = write_tsv_summary(
        out,
        out / "list.tsv",
        ["word"],
        [("kot", SourceFlag.SGJP)],
        TsvSampling(SourceFlag.SGJP),
    )
    assert plain["rows"] == EXPECTED_SAMPLE_ROWS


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
            public_sources=SourceFlag.SGJP,
        )
        for i in range(rows):
            writer.write((str(i),), sampled=False, sources=SourceFlag.SGJP)
    assert writer.sample_rows == expected


def sample_words(path: Path, order: list[int]) -> list[str]:
    """Write ``order`` as sampled rows and return the sampled words."""
    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (path / "t.tsv", path / "sample_t.tsv"),
            ["word"],
            public_sources=SourceFlag.SGJP,
        )
        for i in order:
            writer.write((f"w{i}",), sampled=True, sources=SourceFlag.SGJP)
    assert writer.sample_rows <= MAX_SAMPLE_ROWS
    lines = (path / "sample_t.tsv").read_text(encoding="utf-8").splitlines()
    return [line.split("\t")[0] for line in lines[1:]]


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
            public_sources=SourceFlag.SGJP,
        )
        for i in range(900):
            writer.write(
                (f"w{i}", wide), sampled=True, sources=SourceFlag.SGJP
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


def sample_after(path: Path, order: list[int]) -> tuple[int, set[str]]:
    """Write unsampled rows and return the topped-up sample."""
    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (path / "t.tsv", path / "sample_t.tsv"),
            ["word"],
            public_sources=SourceFlag.SGJP,
        )
        for i in order:
            writer.write((f"w{i}",), sampled=False, sources=SourceFlag.SGJP)
    lines = (path / "sample_t.tsv").read_text(encoding="utf-8").splitlines()
    return writer.sample_rows, {line.split("\t")[0] for line in lines[1:]}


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
            public_sources=SourceFlag.SGJP,
        )
        for i in range(6000):
            writer.write(
                (f"w{i % 3}", str(i)), sampled=True, sources=SourceFlag.SGJP
            )
    assert MIN_SAMPLE_ROWS <= writer.sample_rows <= MAX_SAMPLE_ROWS


def test_streamed_sha256_matches_disk_bytes(tmp_path: Path) -> None:
    """Streamed SHA-256 matches disk bytes and manifest lookup."""
    from polmorfex.core.io import (  # noqa: PLC0415
        RUN_MANIFEST_FILENAME,
        manifest_sha256,
    )
    from polmorfex.sources import compute_sha256  # noqa: PLC0415

    full = tmp_path / "words.tsv"
    sample = tmp_path / "sample_words.tsv"
    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            (full, sample),
            ["word", "note"],
            public_sources=SourceFlag.SGJP,
        )
        for word in ("zażółć", "gęślą", "jaźń"):
            writer.write((word, "ok"), sampled=True, sources=SourceFlag.SGJP)
    summary = writer.summary(tmp_path)
    assert summary["bytes"] == full.stat().st_size
    assert summary["sha256"] == compute_sha256(full)
    sample_info = summary["sample_file"]
    assert isinstance(sample_info, dict)
    assert sample_info["bytes"] == sample.stat().st_size
    assert sample_info["sha256"] == compute_sha256(sample)

    assert manifest_sha256(full) == compute_sha256(full)
    (tmp_path / RUN_MANIFEST_FILENAME).write_text(
        "outputs:\n  words.tsv: deadbeef\n", encoding="utf-8"
    )
    assert manifest_sha256(full) == "deadbeef"
