"""Tests of the korba source package."""

import zipfile
from typing import TYPE_CHECKING

from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    export_raw_sources,
)
from tests.test_helpers import read_jsonl, write_manifest

if TYPE_CHECKING:
    from pathlib import Path

import json

import pytest

from polmorfex.pipeline.lifted_tables import (
    LIFTS,
    join_cells,
    lifted_columns,
    original_columns,
    splitter,
)
from tests.test_helpers import KORBA_RECORD, korba_cells


def test_korba_record_keys_become_columns_and_come_back() -> None:
    """The keys of a record, its attributes and children get columns."""
    lift = LIFTS["korba"]
    cells = korba_cells("TEI/a/ann_morphosyntax.xml", "ann_morphosyntax.xml")
    row = splitter("korba")(cells)
    xml_id = "{http://www.w3.org/XML/1998/namespace}id"
    assert list(row)[:3] == ["member", "layer", "id"]
    assert row["member"] == "TEI/a/ann_morphosyntax.xml"
    assert row["layer"] == "ann_morphosyntax.xml"
    assert not {"node_path", "tag", "record"} & row.keys()
    assert not {"record.tag", "record.text", "record.tail"} & row.keys()
    assert row[f"record.attributes.{xml_id}"] == '"x"'
    assert row["record.attributes.corresp"] == '"t#a"'
    assert row["record.attributes.n"] == ""
    assert row["record.children.tag"] == '["w","w"]'
    assert row["record.children.text"] == '["kot",null]'
    assert row["record.children.attributes"] == '[null,{"a":"b"}]'
    assert row["record.children.children"] == "[null,null]"
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    assert names == ["member", "layer", "id", "record", "dataset"]
    back = json.loads(join_cells(row, names, summary)["record"])
    # The record's own tag, text and tail are not kept.
    assert back == {
        key: value
        for key, value in json.loads(KORBA_RECORD).items()
        if key not in {"tag", "text", "tail"}
    }


def test_korba_record_without_children_comes_back_without() -> None:
    """Missing children and an empty list stay different."""
    lift = LIFTS["korba"]
    summary = lift.describe(list(korba_cells("m", "l")))
    for children, cell in (("", ""), (',"children":[]', "[]")):
        record = '{"tag":"ab","attributes":{"n":"1"}' + children + "}"
        row = splitter("korba")(korba_cells("m/x", "text.xml", record))
        assert row["record.children.tag"] == cell
        names = original_columns(list(row), lifted_columns(summary))
        back = json.loads(join_cells(row, names, summary)["record"])
        assert back == {"attributes": {"n": "1"}} | (
            {"children": []} if children else {}
        )


def test_korba_record_without_attributes_comes_back_without() -> None:
    """A record without attributes has empty attribute columns."""
    lift = LIFTS["korba"]
    cells = korba_cells("m/a", "text.xml", '{"tag":"ab","children":[]}')
    row = splitter("korba")(cells)
    assert row["record.attributes.corresp"] == ""
    summary = lift.describe(list(cells))
    names = original_columns(list(row), lifted_columns(summary))
    back = json.loads(join_cells(row, names, summary)["record"])
    assert back == {"children": []}


def test_korba_record_with_other_keys_is_refused() -> None:
    """A key of the record that is not kept or skipped is refused."""
    record = '{"tag":"seg","attributes":{},"extra":1}'
    with pytest.raises(ValueError, match="outside the columns"):
        splitter("korba")(korba_cells("m/a", "text.xml", record))


def test_korba_has_records_but_no_documents_table(tmp_path: Path) -> None:
    """Headers and skeletons are dropped; segments stay as records."""
    sources = tmp_path / "sources"
    korba = sources / "lexical" / "korba"
    write_manifest(korba, ["korba.zip"], "git")
    with zipfile.ZipFile(korba / "korba.zip", "w") as archive:
        archive.writestr(
            "TEI/a/ann_segmentation.xml",
            '<TEI><text><body><s xml:id="s1"><seg>kot</seg></s></body>'
            "</text></TEI>",
        )
        archive.writestr(
            "TEI/a/header.xml", "<teiHeader><title>T</title></teiHeader>"
        )
        archive.writestr("TEI/a/bad.xml", "<TEI><broken>")
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources,
            output_dir=tmp_path / "raw",
            workers=1,
            source_ids=frozenset({"korba"}),
        )
    )
    directory = result.summary_path.parent / "korba"
    assert not (directory / "documents.jsonl").exists()
    layers = [
        (row["layer"], row["tag"])
        for row in read_jsonl(directory / "records.jsonl")
    ]
    assert layers == [("ann_segmentation.xml", "seg"), ("bad.xml", "")]
