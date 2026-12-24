"""Tests for the tabular copy of Stage 00a in Stage 00b."""

import json
from functools import partial
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.core.io import dump_yaml
from polmorfex.core.source_flags import SPECS_BY_ID, SourceSpec
from polmorfex.pipeline.lifted_tables import (
    LIFTS,
)
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.word_extraction import (
    RawSource,
    extract_words,
    read_raw_records,
)
from polmorfex.pipeline.word_extraction.native import token_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from tests.test_helpers import (
    SENTENCE,
    export,
    export_files,
    load_yaml_mapping,
    write_manifest,
)

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture(autouse=True)
def _demo_source(monkeypatch: pytest.MonkeyPatch) -> None:
    """Register a stand-in corpus of sentences in JSON cells."""
    monkeypatch.setitem(SPECS_BY_ID, "demo", SourceSpec.of("demo"))
    monkeypatch.setitem(
        SOURCE_READERS,
        "demo",
        partial(token_words, field="sentence", json_cells=True),
    )
    monkeypatch.setitem(READERS_BY_ID, "demo", SimpleNamespace(files=()))


def test_every_record_and_cell_is_kept(tmp_path: Path) -> None:
    """One row per record, with the cells exactly as 00a has them."""
    rows: list[dict[str, Any]] = [
        {"label": 4, "sentence": SENTENCE, "dataset": "demo"},
        {"label": None, "sentence": "a\tb\n", "dataset": "demo"},
        {"dataset": "demo"},
    ]
    directory = export(tmp_path, rows)
    table = directory / "demo" / "records.tsv"
    header, *lines = table.read_text(encoding="utf-8").splitlines()
    assert header.split("\t") == ["label", "sentence", "dataset"]
    assert len(lines) == len(rows)
    summary = load_yaml_mapping(
        (directory / "SUMMARY.yaml").read_text("utf-8")
    )
    entry = summary["tables"]["demo"]["train.jsonl"]["records"]
    assert entry["rows"] == len(rows)
    assert entry["columns"] == ["label", "sentence", "dataset"]
    assert entry["json_columns"] == ["label", "sentence"]
    # The same records come back from the table as from Stage 00a.
    raw_entry = {
        "columns": ["label", "sentence", "dataset"],
        "json_columns": ["label", "sentence"],
    }
    original = list(
        read_raw_records(
            tmp_path / "raw" / "demo" / "records.jsonl",
            "train.jsonl",
            "records",
            raw_entry,
        )
    )
    copied = list(read_raw_records(table, "train.jsonl", "records", entry))
    assert copied == original
    assert [row.cells["label"] for row in copied] == ["4", "null", ""]
    assert (directory / "demo" / "sample_records.tsv").is_file()


def test_words_are_found_from_the_copied_table(tmp_path: Path) -> None:
    """Stage 00c extracts the tokens of the text with their spans."""
    directory = export(
        tmp_path, [{"label": 4, "sentence": SENTENCE, "dataset": "demo"}]
    )
    summary = load_yaml_mapping(
        (directory / "SUMMARY.yaml").read_text("utf-8")
    )
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    table = extract_words(
        RawSource(directory, "demo", summary["tables"]["demo"]), scratch
    )
    header, *lines = table.read_text(encoding="utf-8").splitlines()
    rows = [
        dict(zip(header.split("\t"), line.split("\t"), strict=True))
        for line in lines
    ]
    assert [row["word"] for row in rows] == [
        "Kot",
        ",",
        "@Konto",
        "Foo-bar",
        ".",
    ]
    assert all(
        row["label"] == "4" and row["source_row"] == "1" for row in rows
    )
    assert all(
        SENTENCE[int(row["start"]) : int(row["end"])] == row["word"]
        for row in rows
    )


def test_files_with_the_same_columns_share_one_table(tmp_path: Path) -> None:
    """Rows of both files go to one table, one file after the other."""
    columns = ["sentence", "dataset"]
    directory = export_files(
        tmp_path, {"a.jsonl": columns, "b.jsonl": columns}
    )
    assert sorted(path.name for path in (directory / "demo").iterdir()) == [
        "records.tsv",
        "sample_records.tsv",
    ]
    header, *lines = (
        (directory / "demo" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert header.split("\t") == columns
    summary = load_yaml_mapping(
        (directory / "SUMMARY.yaml").read_text("utf-8")
    )
    assert list(summary["tables"]["demo"]) == ["demo"]
    table = summary["tables"]["demo"]["demo"]["records"]
    assert table["rows"] == len(lines)
    assert table["columns"] == columns
    records = list(
        read_raw_records(directory / table["path"], "demo", "records", table)
    )
    assert [(row.file, row.number) for row in records] == [
        ("demo", 1),
        ("demo", 2),
    ]


def test_files_with_different_columns_keep_their_own_tables(
    tmp_path: Path,
) -> None:
    """A table is shared only when the columns agree."""
    directory = export_files(
        tmp_path,
        {"a.jsonl": ["sentence", "dataset"], "b.jsonl": ["text", "dataset"]},
    )
    assert (directory / "demo" / "a.jsonl" / "records.tsv").is_file()
    assert (directory / "demo" / "b.jsonl" / "records.tsv").is_file()


def test_dropped_columns_are_not_in_the_tables() -> None:
    """The columns of the other reshaped sources are gone."""
    nkjp = ["tokens", "nkjp_ids", "nkjp_text", "split", "dataset"]
    assert LIFTS["nkjp1m"].columns_of(nkjp) == ["tokens", "dataset"]
    uw = ["fields", "headword", "id", "senses", "tags", "url", "dataset"]
    columns = LIFTS["obserwatorium_uw"].columns_of(uw)
    assert columns[:3] == [
        "fields.Odsyłacze.text",
        "fields.Odsyłacze.html",
        "fields.Informacje dodatkowe.text",
    ]
    assert "fields.Hasło opublikowane.html" not in columns
    assert "fields.Aktualizacja hasła.html" not in columns
    assert "fields.Odsyłacze.text" in columns
    assert "fields.Wymowa.text" not in columns
    assert columns[-7:] == [
        "headword",
        "senses.tags.label",
        "senses.fields.label",
        "senses.fields.text",
        "senses.fields.html",
        "tags.label",
        "dataset",
    ]
    assert len(columns) == 2 * 22 - 11 - 6 + 7


def test_00b_sample_does_not_duplicate_dataset_with_sources(
    tmp_path: Path,
) -> None:
    """Samples keep ``dataset`` and omit redundant ``sources``."""
    sources = tmp_path / "sources"
    write_manifest(sources / "lexical" / "sgjp", ["sgjp.tab"], "git")
    write_manifest(
        sources / "lexical" / "wiktionary_prefixes", ["prefixes.tsv"], "git"
    )
    raw = tmp_path / "raw"
    sgjp_path = raw / "sgjp" / "records.jsonl"
    sgjp_path.parent.mkdir(parents=True)
    sgjp_path.write_text(
        json.dumps({"form": "kota", "lemma": "kot", "dataset": "sgjp"}) + "\n",
        encoding="utf-8",
    )
    pref_path = raw / "wiktionary_prefixes" / "records.jsonl"
    pref_path.parent.mkdir(parents=True)
    pref_path.write_text(
        json.dumps(
            {
                "prefix": "a",
                "sources": "en,pl",
                "dataset": "wiktionary_prefixes",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (raw / "SUMMARY.yaml").write_text(
        dump_yaml(
            {
                "tables": {
                    "sgjp": {
                        "sgjp.tab": {
                            "records": {
                                "path": "sgjp/records.jsonl",
                                "columns": ["form", "lemma", "dataset"],
                                "json_columns": [],
                            }
                        }
                    },
                    "wiktionary_prefixes": {
                        "prefixes.tsv": {
                            "records": {
                                "path": "wiktionary_prefixes/records.jsonl",
                                "columns": ["prefix", "sources", "dataset"],
                                "json_columns": [],
                            }
                        }
                    },
                }
            }
        ),
        encoding="utf-8",
    )
    out = tmp_path / "words"
    export_source_words(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=sources,
            output_dir=out,
            sources=("sgjp", "wiktionary_prefixes"),
        )
    )
    sgjp_lines = (
        (out / "sgjp" / "sample_records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert sgjp_lines == [
        "form\tlemma\thomonym\tdataset",
        "kota\tkot\t\tsgjp",
    ]
    pref_lines = (
        (out / "wiktionary_prefixes" / "sample_records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert pref_lines == [
        "prefix\tsources",
        "a\ten,pl",
    ]
    out_summary = load_yaml_mapping(
        (out / "SUMMARY.yaml").read_text(encoding="utf-8")
    )
    sgjp_meta = out_summary["tables"]["sgjp"]["sgjp.tab"]["records"]
    assert sgjp_meta["json_columns"] == []
    assert sgjp_meta["split_id_columns"] == {
        "lemma": {
            "columns": ["lemma", "homonym"],
            "separator": ":",
            "optional_parts": ["homonym"],
            "json_encoded": False,
        }
    }
    pref_meta = out_summary["tables"]["wiktionary_prefixes"]["prefixes.tsv"][
        "records"
    ]
    assert pref_meta["constant_columns"] == {"dataset": "wiktionary_prefixes"}
