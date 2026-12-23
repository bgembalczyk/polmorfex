"""Tests of the ccpl source package."""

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
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.readers import Entry
from polmorfex.source_modules.ccpl.table import (
    COLUMNS,
    build_token,
    split_record,
    split_token,
)
from tests.test_helpers import FULL_TOKEN, assert_staged, get_reader

if TYPE_CHECKING:
    from pathlib import Path


def test_ccpl_reads_both_releases_but_not_resource_forks(
    tmp_path: Path,
) -> None:
    """A document of both releases counts twice; macOS forks never."""
    reader = get_reader("ccpl")
    xml = (
        "<chunkList><tok><orth>leci</orth>"
        '<lex disamb="1"><base>lecie\u0107</base><ctag>fin</ctag></lex>'
        "</tok></chunkList>"
    )
    paths = (tmp_path / "new.zip", tmp_path / "old.zip")
    for path in paths:
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(f"{path.stem}/1.ann.xml", xml)
            archive.writestr(f"__MACOSX/{path.stem}/._1.ann.xml", "junk")
    leci = Entry("leci", "lecie\u0107", "fin", token=True)
    assert assert_staged(reader(paths), tmp_path) == [leci, leci]


def test_ccpl_empty_document_gives_no_words(tmp_path: Path) -> None:
    """A document without tokens adds nothing; the other one does."""
    reader = get_reader("ccpl")
    paths = (tmp_path / "new.zip", tmp_path / "old.zip")
    with zipfile.ZipFile(paths[0], "w") as archive:
        archive.writestr("new/1.ann.xml", "<chunkList/>")
    with zipfile.ZipFile(paths[1], "w") as archive:
        archive.writestr(
            "old/1.ann.xml",
            "<chunkList><tok><orth>kot</orth>"
            '<lex disamb="1"><base>kot</base>'
            "<ctag>subst:sg:nom:m2</ctag></lex></tok></chunkList>",
        )
    assert assert_staged(reader(paths), tmp_path) == [
        Entry("kot", "kot", "subst:sg:nom:m2", token=True)
    ]


def test_ccpl_keeps_the_words_of_a_broken_document(tmp_path: Path) -> None:
    """Broken XML without ``<lex>`` defers in 00b."""
    reader = get_reader("ccpl")
    path = tmp_path / "a.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("a/1.ann.xml", "<tok><orth>jest</orth><base>M/base>")
    assert list(reader((path,)).read()) == [Entry("jest", token=True)]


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
    assert "id" not in row
    assert row["orth"] == '["a","a","a"]'
    assert row["lex.base"] == "[[],[],[]]"
    assert "ann.chan" not in row
    assert json.loads(row["ns"]) == [0, 1]
    assert not {"chunk", "parse_error", "raw_xml"} & row.keys()


def test_ccpl_token_content_gets_columns_and_comes_back() -> None:
    """The form, analyses and names of a token are lists and values."""
    columns = split_token(FULL_TOKEN)
    assert columns == {
        "orth": "Ala",
        "lex.base": ["Ala", "ala"],
        "lex.ctag": ["subst:sg:nom:f", "xxx"],
        "segments.orth": [],
        "segments.lex.base": [],
        "segments.lex.ctag": [],
        "segments.ns": [],
    }
    cells = {name: json.dumps(value) for name, value in columns.items()}
    back = build_token(cells)
    # The ``ann`` elements and the white space are not kept.
    assert [c["tag"] for c in back["children"]] == ["orth", "lex", "lex"]
    assert split_token(back) == columns


@pytest.mark.parametrize(
    "children",
    [
        [{"tag": "lex", "attributes": {"disamb": "1"}, "children": []}],
        [{"tag": "orth", "text": "a"}, {"tag": "x"}],
        [
            {"tag": "orth", "text": "a"},
            {"tag": "ann", "attributes": {"chan": "c"}, "text": "0"},
            {
                "tag": "lex",
                "attributes": {"disamb": "1"},
                "children": [
                    {"tag": "base", "text": "a"},
                    {"tag": "ctag", "text": "b"},
                ],
            },
        ],
        [
            {"tag": "orth", "text": "a"},
            {
                "tag": "lex",
                "attributes": {"disamb": "0"},
                "children": [
                    {"tag": "base", "text": "a"},
                    {"tag": "ctag", "text": "b"},
                ],
            },
        ],
        [{"tag": "orth", "text": "a", "tail": "x"}],
    ],
)
def test_ccpl_token_content_that_would_be_lost_is_refused(
    children: list[dict[str, Any]],
) -> None:
    """Another order, tag, ``disamb`` or text is an error."""
    with pytest.raises(ValueError, match="outside the columns"):
        split_token({"tag": "tok", "children": children})


def test_ccpl_broken_document_without_tokens_has_no_cells() -> None:
    """A document that is not XML and has no ``tok`` is empty."""
    record = {"parse_error": "mismatched tag", "raw_xml": "<sentence>"}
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
    assert row["orth"] == row["lex.base"] == row["ns"] == ""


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


def test_raw_xml_keeps_analyses_and_bad_documents(tmp_path: Path) -> None:
    """Keep every analysis plus the native tree and malformed XML."""
    sources = tmp_path / "sources"
    ccpl = sources / "lexical" / "ccpl"
    write_manifest(ccpl, ["corpus.zip"], "git")
    with zipfile.ZipFile(ccpl / "corpus.zip", "w") as archive:
        archive.writestr(
            "good.xml",
            '<chunkList><chunk id="c"><sentence id="s"><tok>'
            '<orth>Koty</orth><lex disamb="1"><base>kot</base></lex>'
            "<lex><base>kota</base></lex></tok></sentence></chunk></chunkList>",
        )
        archive.writestr("bad.xml", "<chunkList><broken>")
        archive.writestr("empty.xml", "<chunkList><chunk id='c'/></chunkList>")
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources, output_dir=tmp_path / "out", workers=1
        )
    )
    directory = result.summary_path.parent / "ccpl"
    assert not (directory / "documents.jsonl").exists()
    good, bad, empty = read_jsonl(directory / "records.jsonl")
    assert good["id"] == "s"
    content = good["record"]
    assert [node["tag"] for node in content["children"][0]["children"]] == [
        "orth",
        "lex",
        "lex",
    ]
    assert bad["node_path"] == ""
    assert bad["record"]["raw_xml"] == "<chunkList><broken>"
    assert bad["record"]["parse_error"]
    assert (empty["member"], empty["tag"]) == ("empty.xml", "chunkList")


def test_sources_with_several_inputs_keep_a_directory_per_file(
    tmp_path: Path,
) -> None:
    """Only a source with a single input is flattened."""
    sources = tmp_path / "sources"
    ccpl = sources / "lexical" / "ccpl"
    write_manifest(ccpl, ["a.zip", "b.zip"], "git")
    for name in ("a.zip", "b.zip"):
        with zipfile.ZipFile(ccpl / name, "w") as archive:
            archive.writestr(
                "d.xml", "<chunkList><sentence id='s'/></chunkList>"
            )
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources, output_dir=tmp_path / "raw", workers=1
        )
    )
    root = result.summary_path.parent / "ccpl"
    assert sorted(path.name for path in root.iterdir()) == ["a.zip", "b.zip"]
    assert (root / "a.zip" / "records.jsonl").is_file()
