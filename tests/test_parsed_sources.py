"""Tests for the Stage 00c source exports."""

from typing import TYPE_CHECKING

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from polmorfex.core.io import dump_yaml, load_yaml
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
    encode,
    parse_sources,
    parsed_word_inputs,
)
from polmorfex.pipeline.word_extraction import SOURCE_READERS
from polmorfex.readers import READERS_BY_ID, Entry
from tests.test_base_lemmas_and_relations import write_manifest

if TYPE_CHECKING:
    from pathlib import Path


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
    written = write_parquet(path, "sgjp", records, threaded=True)
    assert written.rows == len(records)
    assert not list(tmp_path.glob("*.full"))
    full = parquet_readers(path, 4, Entry._fields)
    assert len(full) == len(records)
    assert [item for reader in full for item in reader()] == [entry, other]
    projected = parquet_readers(path, 4, ("form", "inflection"))
    assert [item for reader in projected for item in reader()] == [
        Entry(entry.form, inflection=entry.inflection),
        Entry(other.form),
    ]


def test_legacy_tsv_is_rejected(tmp_path: Path) -> None:
    """Older normalized TSV tables are rejected with a clear error."""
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
    with pytest.raises(ValueError, match="Expected a Parquet source table"):
        parsed_word_inputs(tmp_path, 1)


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
        "\t".join(columns) + "\nkot\tkotek\tN\tN\tek\tsuffix\tmorphynet\n",
        encoding="utf-8",
    )
    (native / "SUMMARY.yaml").write_text(
        dump_yaml(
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
    assert {row["source_table"] for row in rows} == {"records"}
    assert "source_row" not in rows[0]
    assert "source_file" not in rows[0]
    assert [row["form"] for row in rows] == ["kot", "kotek"]
    # Only the columns with a value are in the table and its sample.
    summary = load_yaml(result.summary_path.read_text(encoding="utf-8"))
    kept = summary["tables"]["morphynet"]["columns"]
    assert pq.read_schema(path).names == kept
    assert {"form", "token", "form_key", "sources"} <= set(kept)
    assert {"affix", "pos", "links"} <= set(kept)
    assert not {"name_type", "inflection", "homonym"} & set(kept)
    sample = path.with_name("sample_entries.tsv")
    header = sample.read_text(encoding="utf-8").split("\n", 1)[0]
    assert header.split("\t") == kept
    assert summary["tables"]["morphynet"]["sample_file"]["columns"] == kept


def test_every_reader_has_a_native_normalization_adapter() -> None:
    """No registered source can accidentally bypass Stage 00b."""
    assert ADAPTERS.keys() == SOURCE_READERS.keys() == READERS_BY_ID.keys()


def test_a_column_without_values_is_not_written(tmp_path: Path) -> None:
    """Optional columns with only empty cells are not written."""
    origin = {"source_table": "records", "source_field": "form"}
    records = [
        (Entry("kot", "kot", token=True), origin),
        (Entry("pies", "pies", token=True), origin),
    ]
    path = tmp_path / PARQUET_FILENAME
    written = write_parquet(path, "x", records)
    assert written.columns == (
        "form",
        "lemma",
        "token",
        "form_key",
        "lemma_key",
        "sources",
        "source_table",
        "source_field",
    )
    assert pq.read_schema(path).names == list(written.columns)
    readers = parquet_readers(path, 1, Entry._fields)
    assert [item for reader in readers for item in reader()] == [
        Entry("kot", "kot", token=True),
        Entry("pies", "pies", token=True),
    ]


def test_required_columns_stay_when_they_are_empty(tmp_path: Path) -> None:
    """A source with no form still has the six columns."""
    origin = {"source_table": "records", "source_field": "form"}
    path = tmp_path / PARQUET_FILENAME
    written = write_parquet(path, "x", [(Entry(""), origin)])
    assert written.columns == (
        "form",
        "token",
        "form_key",
        "sources",
        "source_table",
        "source_field",
    )


def test_a_column_with_one_value_is_kept(tmp_path: Path) -> None:
    """One row of a source is enough to have the column."""
    origin = {"source_table": "records", "source_field": "form"}
    path = tmp_path / PARQUET_FILENAME
    records = [
        (Entry("a"), origin),
        (
            Entry("b", inflection=(("b",), 1, "x"), links=(("b", "c", "r"),)),
            origin,
        ),
    ]
    written = write_parquet(path, "x", records)
    assert {"inflection", "links"} <= set(written.columns)
    readers = parquet_readers(path, 1, ("form", "inflection", "affix"))
    assert [item for reader in readers for item in reader()] == [
        Entry("a"),
        Entry("b", inflection=(("b",), 1, "x")),
    ]


def test_a_table_with_a_foreign_column_is_refused(tmp_path: Path) -> None:
    """Only the columns of the schema, with their types, are read."""
    path = tmp_path / PARQUET_FILENAME
    pq.write_table(pa.table({"form": ["a"], "other": ["b"]}), path)
    with pytest.raises(ValueError, match="Unexpected Parquet schema"):
        parquet_readers(path, 1, ("form",))
