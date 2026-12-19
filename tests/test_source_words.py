"""Tests for the tabular copy of Stage 00a in Stage 00b."""

import json
from typing import TYPE_CHECKING, Any

import pytest
import yaml

from polmorfex.pipeline.ccpl_table import COLUMNS, split_record
from polmorfex.pipeline.lifted_tables import (
    LIFTS,
    join_cells,
    lifted_columns,
    original_columns,
    splitter,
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
    assert header.split("\t") == ["label", "sentence", "dataset"]
    assert len(lines) == len(rows)
    summary = yaml.safe_load((directory / "SUMMARY.yaml").read_text("utf-8"))
    entry = summary["tables"]["8tags"]["train.jsonl"]["records"]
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
    """Rows of both files go to one table, one file after the other."""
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
    assert header.split("\t") == columns
    summary = yaml.safe_load((directory / "SUMMARY.yaml").read_text("utf-8"))
    assert list(summary["tables"]["8tags"]) == ["8tags"]
    table = summary["tables"]["8tags"]["8tags"]["records"]
    assert table["rows"] == len(lines)
    assert table["columns"] == columns
    records = list(
        read_raw_records(directory / table["path"], "8tags", "records", table)
    )
    assert [(row.file, row.number) for row in records] == [
        ("8tags", 1),
        ("8tags", 2),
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


def test_ccpl_sentence_is_spread_over_columns_by_tag() -> None:
    """Each tag under the sentence gets a column; ``ns`` gets places."""
    token = {"tag": "tok", "children": [{"tag": "orth", "text": "a"}]}
    record = {
        "tag": "sentence",
        "attributes": {"id": "sent1"},
        "text": "\n ",
        "tail": "\n",
        "children": [
            token,
            {"tag": "ns", "tail": "\n"},
            token,
            {"tag": "ns"},
            token,
        ],
    }
    row = split_record(
        {
            "member": "a/1.ann.xml",
            "layer": "ccl",
            "node_path": "0/0/0",
            "tag": "sentence",
            "id": "sent1",
            "record": json.dumps(record),
            "dataset": "ccpl",
        }
    )
    assert list(row) == list(COLUMNS)
    assert row["id"] == "sent1"
    assert json.loads(row["tok"]) == [token, token, token]
    assert json.loads(row["ns"]) == [0, 1]
    assert (row["lex"], row["chunk"], row["parse_error"]) == ("", "", "")


def test_ccpl_broken_document_keeps_its_error_and_text() -> None:
    """A document that is not XML has no tags, only its error."""
    record = {"parse_error": "mismatched tag", "raw_xml": "<tok>"}
    row = split_record(
        {
            "member": "a/1.ann.xml",
            "layer": "ccl",
            "node_path": "",
            "tag": "",
            "id": "",
            "record": json.dumps(record),
            "dataset": "ccpl",
        }
    )
    assert json.loads(row["parse_error"]) == "mismatched tag"
    assert json.loads(row["raw_xml"]) == "<tok>"
    assert row["tok"] == ""


def test_ccpl_content_outside_the_columns_is_refused() -> None:
    """A tag without a column is an error, not a lost element."""
    record = {"tag": "sentence", "children": [{"tag": "unknown"}]}
    with pytest.raises(ValueError, match="outside the columns"):
        split_record(
            {
                "id": "",
                "record": json.dumps(record),
                "dataset": "ccpl",
            }
        )


def kaikki_cells() -> dict[str, str]:
    """Return the cells of a Stage 00a row of the English Wiktionary."""
    forms = [
        {"form": "kota", "tags": ["genitive"], "source": "declension"},
        {"form": "kot"},
    ]
    return {
        "forms": json.dumps(forms, separators=(",", ":")),
        "lang": '"Polish"',
        "lang_code": '"pl"',
        "senses": "",
        "sounds": "[]",
        "word": '"kot"',
        "wikipedia": '["Kot"]',
        "dataset": "kaikki_enwiktionary",
    }


def test_kaikki_keys_become_columns_of_values() -> None:
    """Each key of a list of objects gets a column of its values."""
    cells = kaikki_cells()
    columns = LIFTS["kaikki_enwiktionary"].columns_of(list(cells))
    assert "lang" not in columns
    assert "wikipedia" not in columns
    assert columns[:3] == ["forms.form", "forms.source", "forms.tags"]
    row = splitter("kaikki_enwiktionary")(cells)
    assert list(row) == columns
    assert json.loads(row["forms.form"]) == ["kota", "kot"]
    assert json.loads(row["forms.source"]) == ["declension", None]
    assert json.loads(row["forms.tags"]) == [["genitive"], None]
    assert row["senses.glosses"] == ""
    assert row["sounds.ipa"] == "[]"
    assert row["word"] == '"kot"'


def test_kaikki_columns_join_back_to_the_lists_of_objects() -> None:
    """The records come back, except for the order of their keys."""
    lift = LIFTS["kaikki_enwiktionary"]
    cells = kaikki_cells()
    row = lift.split_cells(cells)
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    assert names == ["forms", "senses", "sounds", "word", "dataset"]
    back = join_cells(row, names, summary)
    assert json.loads(back["forms"]) == json.loads(cells["forms"])
    assert back["senses"] == ""
    assert back["sounds"] == "[]"
    assert back["word"] == cells["word"]


def test_object_with_an_unknown_key_or_null_is_refused() -> None:
    """A key without a column, or a null, would not come back."""
    for forms in ('[{"form":"a","unknown":1}]', '[{"form":null}]'):
        cells = kaikki_cells() | {"forms": forms}
        with pytest.raises(ValueError, match="outside the columns"):
            splitter("kaikki_enwiktionary")(cells)


def korba_cells(member: str, layer: str) -> dict[str, str]:
    """Return the cells of a Stage 00a KORBA row."""
    return {
        "member": member,
        "layer": layer,
        "node_path": "0/1",
        "tag": "seg",
        "id": "x",
        "record": '{"tag":"seg","attributes":{"id":"x"},"tail":"\\n"}',
        "dataset": "korba",
    }


def test_korba_record_keys_become_columns_and_come_back() -> None:
    """An object column gets a column of its own for each key."""
    lift = LIFTS["korba"]
    cells = korba_cells("TEI/a/ann_morphosyntax.xml", "ann_morphosyntax.xml")
    row = splitter("korba")(cells)
    assert "member" not in row
    assert list(row)[4:9] == [
        "record.tag",
        "record.attributes",
        "record.text",
        "record.tail",
        "record.children",
    ]
    assert row["record.text"] == ""
    assert json.loads(row["record.attributes"]) == {"id": "x"}
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    back = join_cells(row, names, summary)
    assert json.loads(back["record"]) == json.loads(cells["record"])


def test_korba_documents_are_told_apart_by_their_layers() -> None:
    """A document starts at a morphosyntax row after another layer."""
    layers = ["ann_morphosyntax.xml", "ann_segmentation.xml", "text.xml"]
    split = splitter("korba")
    for directory in ("TEI/a", "TEI/b"):
        for layer in layers:
            split(korba_cells(f"{directory}/{layer}", layer))
    # Documents with morphosyntax only have nothing to mix up.
    for directory in ("TEI/c", "TEI/d"):
        split(korba_cells(f"{directory}/{layers[0]}", layers[0]))


def test_korba_documents_that_the_layers_do_not_tell_are_refused() -> None:
    """Segmentation of a group of documents cannot be told apart."""
    layers = ["ann_morphosyntax.xml", "ann_segmentation.xml"]
    split = splitter("korba")
    split(korba_cells("TEI/a/ann_morphosyntax.xml", layers[0]))
    split(korba_cells("TEI/a/ann_segmentation.xml", layers[1]))
    with pytest.raises(ValueError, match="not told apart"):
        split(korba_cells("TEI/b/ann_segmentation.xml", layers[1]))


def test_unisegments_annotation_keys_become_columns_and_come_back() -> None:
    """The escaped JSON of the annotation gets a column for each key."""
    lift = LIFTS["unisegments_metamorphosis"]
    payload = '{"PPM": "7.1", "segmentation": [{"span": [0, 1]}]}'
    cells = {
        "form": "ab",
        "annotation_json": payload.replace('"', '\\"'),
        "dataset": "unisegments_metamorphosis",
    }
    row = lift.split_cells(cells)
    assert row["annotation_json.PPM"] == '"7.1"'
    assert row["annotation_json.UD_feats"] == ""
    assert json.loads(row["annotation_json.segmentation"]) == [
        {"span": [0, 1]}
    ]
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    back = join_cells(row, names, summary)
    assert json.loads(
        back["annotation_json"].replace('\\"', '"')
    ) == json.loads(payload)
    empty = lift.split_cells(cells | {"annotation_json": "{}"})
    assert join_cells(empty, names, summary)["annotation_json"] == "{}"
    with pytest.raises(ValueError, match="outside the columns"):
        lift.split_cells(cells | {"annotation_json": "not json"})


def test_dropped_columns_are_not_in_the_tables() -> None:
    """The columns of the other reshaped sources are gone."""
    nkjp = ["tokens", "nkjp_ids", "nkjp_text", "split", "dataset"]
    assert LIFTS["nkjp1m"].columns_of(nkjp) == ["tokens", "split", "dataset"]
    uw = ["fields", "headword", "id", "senses", "tags", "url", "dataset"]
    assert LIFTS["obserwatorium_uw"].columns_of(uw) == [
        "fields.label",
        "fields.text",
        "fields.html",
        "headword",
        "senses.tags",
        "senses.fields",
        "tags.label",
        "dataset",
    ]
