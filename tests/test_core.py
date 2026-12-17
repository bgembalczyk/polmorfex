"""Tests for shared core readers, I/O, morphology, and source flags."""

import json
from contextlib import ExitStack
from typing import TYPE_CHECKING

import pytest

from polmorfex.core.io import (
    SampledTsvWriter,
    load_lemma_set,
    read_column_set,
    read_key_value_map,
    write_tsv_summary,
)
from polmorfex.core.morphology import (
    cut_positions,
    join_morphs,
    lcp_len,
)
from polmorfex.core.readers import SourceInput, parse_nkjp, parse_tab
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

if TYPE_CHECKING:
    from pathlib import Path

_EXPECTED_LCP = 3
_EXPECTED_SAMPLE_ROWS = 1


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
def test_load_lemma_set_rejects_malformed_file(
    content: str,
    tmp_path: Path,
) -> None:
    """A wrong header or short row is an error, not empty masks."""
    path = tmp_path / "lemmas.tsv"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ValueError, match=r"lemmas\.tsv"):
        load_lemma_set(path)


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
    assert lcp_len("kotek", "kotka") == _EXPECTED_LCP
    assert cut_positions("nie+kot+a") == {3, 6}
    assert join_morphs(("nie", "", "kot", "a")) == "nie+kot+a"

    out = tmp_path / "out"
    with ExitStack() as stack:
        writer = SampledTsvWriter(
            stack,
            out / "items.tsv",
            out / "sample_items.tsv",
            ["word", "morphs"],
        )
        writer.write(("kot", "kot"), sampled=True)
        writer.write(("pies", "pies"), sampled=False)

    summary = writer.summary(out, storage="local")
    sample_info = summary["sample_file"]
    assert isinstance(sample_info, dict)
    assert summary["rows"] == len(("kot", "pies"))
    assert sample_info == {
        "path": "sample_items.tsv",
        "storage": "git",
        "rows": _EXPECTED_SAMPLE_ROWS,
        "sha256": sample_info["sha256"],
    }
    assert read_column_set(out / "items.tsv", "word") == {"kot", "pies"}
    assert read_key_value_map(out / "items.tsv", "word", "morphs") == {
        "kot": "kot",
        "pies": "pies",
    }
    plain = write_tsv_summary(
        out, out / "list.tsv", ["word"], ["kot"], storage="git"
    )
    assert plain["rows"] == _EXPECTED_SAMPLE_ROWS
