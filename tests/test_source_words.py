"""Tests for the tabular copy of Stage 00a in Stage 00b."""

import json
from typing import TYPE_CHECKING, Any

import yaml

from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.word_extraction import (
    RawSource,
    extract_words,
    read_raw_records,
)
from tests.test_base_lemmas_and_relations import write_manifest

if TYPE_CHECKING:
    from pathlib import Path

SENTENCE = "Kot, @Konto Foo-bar."


def write_raw(root: Path, rows: list[dict[str, Any]]) -> None:
    """Write a Stage 00a export of the 8tags source."""
    path = root / "8tags" / "records.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )
    (root / "SUMMARY.yaml").write_text(
        yaml.safe_dump(
            {
                "tables": {
                    "8tags": {
                        "train.jsonl": {
                            "records": {
                                "path": path.relative_to(root).as_posix(),
                                "columns": ["label", "sentence", "dataset"],
                                "json_columns": ["label", "sentence"],
                            }
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )


def export(tmp_path: Path, rows: list[dict[str, Any]]) -> Path:
    """Run Stage 00b over ``rows`` and return its output directory."""
    sources = tmp_path / "sources"
    write_manifest(sources / "texts" / "8tags", ["train.jsonl"], "git")
    raw = tmp_path / "raw"
    write_raw(raw, rows)
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=sources,
            output_dir=tmp_path / "words",
            sources=("8tags",),
        )
    )
    return result.summary_path.parent


def test_every_record_and_cell_is_kept(tmp_path: Path) -> None:
    """One row per record, with the cells exactly as 00a has them."""
    rows: list[dict[str, Any]] = [
        {"label": 4, "sentence": SENTENCE, "dataset": "8tags"},
        {"label": None, "sentence": "a\tb\n", "dataset": "8tags"},
        {"dataset": "8tags"},
    ]
    directory = export(tmp_path, rows)
    table = directory / "8tags" / "records.tsv"
    header, *lines = table.read_text(encoding="utf-8").splitlines()
    assert header.split("\t") == ["source_row", "label", "sentence", "dataset"]
    assert len(lines) == len(rows)
    summary = yaml.safe_load((directory / "SUMMARY.yaml").read_text("utf-8"))
    entry = summary["tables"]["8tags"]["train.jsonl"]["records"]
    assert entry["rows"] == len(rows)
    assert entry["columns"] == ["label", "sentence", "dataset"]
    assert entry["json_columns"] == ["label", "sentence"]
    assert entry["tsv_columns"] == header.split("\t")
    # The same records come back from the table as from Stage 00a.
    raw_entry = {
        "columns": ["label", "sentence", "dataset"],
        "json_columns": ["label", "sentence"],
    }
    original = list(
        read_raw_records(
            tmp_path / "raw" / "8tags" / "records.jsonl",
            "train.jsonl",
            "records",
            raw_entry,
        )
    )
    copied = list(read_raw_records(table, "train.jsonl", "records", entry))
    assert copied == original
    assert [row.cells["label"] for row in copied] == ["4", "null", ""]
    assert (directory / "8tags" / "sample_records.tsv").is_file()


def test_words_are_found_from_the_copied_table(tmp_path: Path) -> None:
    """Stage 00c extracts the tokens of the text with their spans."""
    directory = export(
        tmp_path, [{"label": 4, "sentence": SENTENCE, "dataset": "8tags"}]
    )
    summary = yaml.safe_load((directory / "SUMMARY.yaml").read_text("utf-8"))
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    table = extract_words(
        RawSource(directory, "8tags", summary["tables"]["8tags"]), scratch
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


def test_jsonl_records_preserve_null_and_missing_cells(tmp_path: Path) -> None:
    """Restore empty cells for missing keys and retain JSON nulls."""
    path = tmp_path / "records.jsonl"
    path.write_text(
        '{"word":null,"dataset":"kaikki_enwiktionary"}\n', encoding="utf-8"
    )
    row = next(
        read_raw_records(
            path,
            "dump.jsonl",
            "records",
            {
                "columns": ["word", "pos", "dataset"],
                "json_columns": ["word", "pos"],
            },
        )
    )
    assert row.cells == {
        "word": "null",
        "pos": "",
        "dataset": "kaikki_enwiktionary",
    }


def write_files(root: Path, files: dict[str, list[str]]) -> None:
    """Write a Stage 00a export of 8tags with several files."""
    tables = {}
    for name, columns in files.items():
        path = root / "8tags" / name / "records.jsonl"
        path.parent.mkdir(parents=True)
        row = {column: f"{name}-{column}" for column in columns}
        path.write_text(json.dumps(row) + "\n", encoding="utf-8")
        tables[name] = {
            "records": {
                "path": path.relative_to(root).as_posix(),
                "columns": columns,
                "json_columns": [],
            }
        }
    (root / "SUMMARY.yaml").write_text(
        yaml.safe_dump({"tables": {"8tags": tables}}), encoding="utf-8"
    )


def export_files(tmp_path: Path, files: dict[str, list[str]]) -> Path:
    """Run Stage 00b over several files of 8tags."""
    sources = tmp_path / "sources"
    write_manifest(sources / "texts" / "8tags", list(files), "git")
    write_files(tmp_path / "raw", files)
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=tmp_path / "words",
        )
    )
    return result.summary_path.parent


def test_files_with_the_same_columns_share_one_table(tmp_path: Path) -> None:
    """Rows of both files go to one table that names their file."""
    columns = ["sentence", "dataset"]
    directory = export_files(
        tmp_path, {"a.jsonl": columns, "b.jsonl": columns}
    )
    assert sorted(path.name for path in (directory / "8tags").iterdir()) == [
        "records.tsv",
        "sample_records.tsv",
    ]
    header, *lines = (
        (directory / "8tags" / "records.tsv")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert header.split("\t") == [
        "source_file",
        "source_row",
        "sentence",
        "dataset",
    ]
    assert [line.split("\t")[:2] for line in lines] == [
        ["a.jsonl", "1"],
        ["b.jsonl", "1"],
    ]
    summary = yaml.safe_load((directory / "SUMMARY.yaml").read_text("utf-8"))
    assert list(summary["tables"]["8tags"]) == ["8tags"]
    table = summary["tables"]["8tags"]["8tags"]["records"]
    assert table["rows"] == len(lines)
    assert table["columns"] == columns
    records = list(
        read_raw_records(directory / table["path"], "8tags", "records", table)
    )
    assert [(row.file, row.number) for row in records] == [
        ("a.jsonl", 1),
        ("b.jsonl", 1),
    ]


def test_files_with_different_columns_keep_their_own_tables(
    tmp_path: Path,
) -> None:
    """A table is shared only when the columns agree."""
    directory = export_files(
        tmp_path,
        {"a.jsonl": ["sentence", "dataset"], "b.jsonl": ["text", "dataset"]},
    )
    assert (directory / "8tags" / "a.jsonl" / "records.tsv").is_file()
    assert (directory / "8tags" / "b.jsonl" / "records.tsv").is_file()
