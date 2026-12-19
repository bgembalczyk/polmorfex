"""Tests for the Stage 00c source exports."""

from typing import TYPE_CHECKING

import pyarrow.parquet as pq
import yaml

from polmorfex.pipeline import parsed_parquet
from polmorfex.pipeline.normalized_words import ADAPTERS
from polmorfex.pipeline.parsed_parquet import (
    PARQUET_FILENAME,
    parquet_readers,
    write_parquet,
)
from polmorfex.pipeline.parsed_sources import (
    COLUMNS,
    ParsedSourcesOptions,
    decode,
    encode,
    parse_sources,
    parsed_word_inputs,
)
from polmorfex.pipeline.word_extraction import SOURCE_READERS
from polmorfex.readers import READERS_BY_ID, Entry
from tests.test_base_lemmas_and_relations import write_manifest

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def test_entry_export_round_trips_source_values(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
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
    row = "\t".join(encode(entry, "sgjp"))
    assert "\n" not in row
    assert decode(row) == entry

    origin = {
        "source_file": "words.tsv",
        "source_table": "records",
        "source_row": "1",
        "source_field": "form",
    }
    other = Entry("drugi", homonym="2")
    path = tmp_path / PARQUET_FILENAME
    monkeypatch.setattr(parsed_parquet, "ROW_GROUP_SIZE", 1)
    records = [(entry, origin), (other, origin)]
    assert write_parquet(path, "sgjp", records, threaded=True) == len(records)
    full = parquet_readers(path, 4, Entry._fields)
    assert len(full) == len(records)
    assert [item for reader in full for item in reader()] == [entry, other]
    projected = parquet_readers(path, 4, ("form", "inflection"))
    assert [item for reader in projected for item in reader()] == [
        Entry(entry.form, inflection=entry.inflection),
        Entry(other.form),
    ]


def test_legacy_tsv_is_still_readable(tmp_path: Path) -> None:
    """A standalone consumer can still read older normalized tables."""
    entry = Entry("starsze", "stary")
    path = tmp_path / "sgjp" / "entries.tsv"
    path.parent.mkdir()
    path.write_text(
        "\t".join(COLUMNS) + "\n" + "\t".join(encode(entry, "sgjp")) + "\n",
        encoding="utf-8",
    )
    (tmp_path / "SUMMARY.yaml").write_text(
        "tables:\n  sgjp:\n    path: sgjp/entries.tsv\n", encoding="utf-8"
    )
    inputs = parsed_word_inputs(tmp_path, 1)
    assert [(source, list(reader())) for source, reader in inputs] == [
        ("sgjp", [entry])
    ]


def test_normalization_keeps_source_record_provenance(tmp_path: Path) -> None:
    """Both entries from one derivation identify the original fields."""
    native = tmp_path / "words"
    source = native / "morphynet"
    source.mkdir(parents=True)
    columns = [
        "source_word",
        "target_word",
        "source_pos",
        "target_pos",
        "morpheme",
        "affix_type",
        "dataset",
    ]
    (source / "records.tsv").write_text(
        "source_row\t" + "\t".join(columns) + "\n"
        "1\tkot\tkotek\tN\tN\tek\tsuffix\tmorphynet\n",
        encoding="utf-8",
    )
    (native / "SUMMARY.yaml").write_text(
        yaml.safe_dump(
            {
                "tables": {
                    "morphynet": {
                        "words.tsv": {
                            "records": {
                                "path": "morphynet/records.tsv",
                                "columns": columns,
                                "json_columns": [],
                            }
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    sources = tmp_path / "sources"
    write_manifest(sources / "lexical" / "morphynet", ["words.tsv"], "git")
    result = parse_sources(
        ParsedSourcesOptions(
            sources_dir=sources,
            source_words_dir=native,
            output_dir=tmp_path / "normalized",
            workers=1,
        )
    )
    path = result.summary_path.parent / "morphynet" / PARQUET_FILENAME
    rows = pq.read_table(path).to_pylist()
    assert [row["source_field"] for row in rows] == [
        "source_word",
        "target_word",
    ]
    assert all(
        row["source_row"] == 1 and row["source_table"] == "records"
        for row in rows
    )
    assert [row["form"] for row in rows] == ["kot", "kotek"]


def test_every_reader_has_a_native_normalization_adapter() -> None:
    """No registered source can accidentally bypass Stage 00b."""
    assert ADAPTERS.keys() == SOURCE_READERS.keys() == READERS_BY_ID.keys()
