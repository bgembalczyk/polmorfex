"""Tests for the Stage 00c source exports."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.normalized_words import _ADAPTERS
from polmorfex.pipeline.parsed_sources import (
    ParsedSourcesOptions,
    _decode,
    _encode,
    parse_sources,
)
from polmorfex.pipeline.source_words import _SOURCE_READERS
from polmorfex.readers import READERS_BY_ID, Entry
from tests.test_base_lemmas_and_relations import _write_manifest

if TYPE_CHECKING:
    from pathlib import Path


def test_entry_export_round_trips_source_values() -> None:
    """Tabs, quotes, line breaks and grouped lemmas stay lossless."""
    entry = Entry(
        'słowo\n"\\',
        "lemat",
        "subst",
        qualifiers="a\tb",
        token=True,
        links=(("kot", "kotek", "family"),),
        inflection=(("lemat", "inny"), 2, "subst"),
    )
    row = "\t".join(_encode(entry, "sgjp"))
    assert "\n" not in row
    assert _decode(row) == entry


def test_normalization_keeps_source_record_provenance(tmp_path: Path) -> None:
    """Both entries from one derivation identify the original fields."""
    native = tmp_path / "words"
    source = native / "morphynet"
    source.mkdir(parents=True)
    (source / "words.tsv").write_text(
        "word\tsource_file\tsource_table\tsource_row\tsource_field\t"
        "source_word\ttarget_word\tsource_pos\ttarget_pos\tmorpheme\t"
        "affix_type\tdataset\n"
        "kot\twords.tsv\trecords\t1\tsource_word\tkot\tkotek\tN\tN\tek\tsuffix\tmorphynet\n"
        "kotek\twords.tsv\trecords\t1\ttarget_word\tkot\tkotek\tN\tN\tek\tsuffix\tmorphynet\n",
        encoding="utf-8",
    )
    (native / "SUMMARY.yaml").write_text(
        "tables:\n  morphynet:\n    path: morphynet/words.tsv\n",
        encoding="utf-8",
    )
    sources = tmp_path / "sources"
    _write_manifest(sources / "lexical" / "morphynet", ["words.tsv"], "git")
    result = parse_sources(
        ParsedSourcesOptions(
            sources_dir=sources,
            source_words_dir=native,
            output_dir=tmp_path / "normalized",
            workers=1,
        )
    )
    path = result.summary_path.parent / "morphynet" / "entries.tsv"
    header, *lines = path.read_text(encoding="utf-8").splitlines()
    rows = [
        dict(zip(header.split("\t"), line.split("\t"), strict=True))
        for line in lines
    ]
    assert [row["source_field"] for row in rows] == [
        "source_word",
        "target_word",
    ]
    assert all(
        row["source_row"] == "1" and row["source_table"] == "records"
        for row in rows
    )
    assert [row["form"] for row in rows] == ["kot", "kotek"]


def test_every_reader_has_a_native_normalization_adapter() -> None:
    """No registered source can accidentally bypass Stage 00b."""
    assert _ADAPTERS.keys() == _SOURCE_READERS.keys() == READERS_BY_ID.keys()
