"""Stage 00b cleanup tests of the ccpl source."""

from typing import TYPE_CHECKING, Any

from polmorfex.pipeline.singleton_lists import (
    DEFER_COLUMNS_COLUMN,
    DEFER_REASON_COLUMN,
    MULTI_ELEMENT_REASON,
    SPARSE_COLUMN_REASON,
    SPARSE_COLUMNS_KEY,
    UNWRAPPED_LISTS_KEY,
)
from polmorfex.pipeline.source_words import (
    SourceWords,
    SourceWordsOptions,
)
from polmorfex.pipeline.source_words.raw_source import RawSource
from polmorfex.source_modules.ccpl.table import SEGMENT_COLUMNS, build_token
from tests.test_helpers import TWO, load_yaml_mapping, write_raw_jsonl
from tests.test_helpers import (
    singleton_lists_write_manifest as write_manifest,
)

if TYPE_CHECKING:
    from pathlib import Path


def test_ccpl_build_token_accepts_unwrapped_lex_cells() -> None:
    """``build_token`` reads unwrapped scalar ``lex.*`` cells."""
    token = build_token(
        {
            "orth": '"kot"',
            "lex.base": '"kot"',
            "lex.ctag": '"subst:sg:nom:m2"',
            "segments": "[]",
        }
    )
    lexes = [c for c in token["children"] if c["tag"] == "lex"]
    assert len(lexes) == 1
    assert lexes[0]["children"] == [
        {"tag": "base", "text": "kot"},
        {"tag": "ctag", "text": "subst:sg:nom:m2"},
    ]


def test_stage00b_ccpl_unwraps_and_defers_multi_lex(tmp_path: Path) -> None:
    """CCPL unwraps singleton ``lex.*`` and defers multi-lex tokens."""
    sources = tmp_path / "sources"
    write_manifest(sources, "ccpl")
    sentence = {
        "tag": "sentence",
        "children": [
            {
                "tag": "tok",
                "children": [
                    {"tag": "orth", "text": "kot"},
                    {
                        "tag": "lex",
                        "attributes": {"disamb": "1"},
                        "children": [
                            {"tag": "base", "text": "kot"},
                            {"tag": "ctag", "text": "subst:sg:nom:m2"},
                        ],
                    },
                ],
            },
            {
                "tag": "tok",
                "children": [{"tag": "orth", "text": "x"}],
            },
            {
                "tag": "tok",
                "children": [
                    {"tag": "orth", "text": "Ala"},
                    {
                        "tag": "lex",
                        "attributes": {"disamb": "1"},
                        "children": [
                            {"tag": "base", "text": "Ala"},
                            {"tag": "ctag", "text": "subst:sg:nom:f"},
                        ],
                    },
                    {
                        "tag": "lex",
                        "attributes": {"disamb": "1"},
                        "children": [
                            {"tag": "base", "text": "ala"},
                            {"tag": "ctag", "text": "xxx"},
                        ],
                    },
                ],
            },
        ],
    }
    write_raw_jsonl(
        tmp_path / "raw",
        "ccpl",
        "a.xml",
        [
            {
                "member": "a/1.ann.xml",
                "layer": "ccl",
                "node_path": "0/0/0",
                "tag": "sentence",
                "id": "s1",
                "record": sentence,
                "dataset": "ccpl",
            }
        ],
        json_columns=["record"],
    )
    out = tmp_path / "00b"
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("ccpl",),
        )
    )
    assert result.records == 1
    assert result.deferred == TWO
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    table = summary["tables"]["ccpl"]["a.xml"]["records"]
    assert table[UNWRAPPED_LISTS_KEY] == ["lex.base", "lex.ctag"]
    assert summary["stats"]["deferred_per_source"] == {"ccpl": TWO}
    assert summary["stats"]["total_deferred"] == TWO
    assert table["deferred_file"]["path"] == "deferred/ccpl/records.tsv"
    assert table["deferred_file"]["rows"] == TWO

    # Active TSV keeps valid unwrapped single-analysis token.
    lines = (out / "ccpl" / "records.tsv").read_text("utf-8").splitlines()
    header = lines[0].split("\t")
    active = [
        dict(zip(header, ln.split("\t"), strict=True)) for ln in lines[1:]
    ]
    assert [r["lex.base"] for r in active] == ['"kot"']
    assert [r["lex.ctag"] for r in active] == ['"subst:sg:nom:m2"']

    # Deferred TSV keeps original lists plus reason and column names.
    d_lines = (
        (out / "deferred" / "ccpl" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    d_header = d_lines[0].split("\t")
    deferred = [
        dict(zip(d_header, ln.split("\t"), strict=True)) for ln in d_lines[1:]
    ]
    assert len(deferred) == TWO
    assert deferred[0]["orth"] == '"x"'
    assert deferred[0][DEFER_REASON_COLUMN] == "ccpl_broken_token"
    assert deferred[0][DEFER_COLUMNS_COLUMN] == "lex.base,lex.ctag"
    assert deferred[1]["orth"] == '"Ala"'
    assert deferred[1]["lex.base"] == '["Ala","ala"]'
    assert deferred[1]["lex.ctag"] == '["subst:sg:nom:f","xxx"]'
    assert deferred[1][DEFER_REASON_COLUMN] == MULTI_ELEMENT_REASON
    assert deferred[1][DEFER_COLUMNS_COLUMN] == "lex.base,lex.ctag"

    # Stage 00c reader skips deferred and restores JSON lists.
    raw_00b = RawSource(out, "ccpl", summary["tables"]["ccpl"])
    read_back = list(raw_00b.records("records"))
    assert len(read_back) == 1
    assert [r.cells["lex.base"] for r in read_back] == ['["kot"]']
    assert [r.cells["lex.ctag"] for r in read_back] == ['["subst:sg:nom:m2"]']


def test_stage00b_ccpl_defers_merged_tokens(tmp_path: Path) -> None:
    """Merged tokens keep their segments only in the deferred table."""
    sources = tmp_path / "sources"
    write_manifest(sources, "ccpl")
    tokens = [
        ("kupiła", "kupić", "praet:sg:f:perf"),
        ("m", "być", "aglt:sg:pri:imperf:nwok"),
        ("kot", "kot", "subst:sg:nom:m2"),
    ]
    children: list[dict[str, Any]] = []
    for orth, base, tag in tokens:
        children.append(
            {
                "tag": "tok",
                "children": [
                    {"tag": "orth", "text": orth},
                    {
                        "tag": "lex",
                        "attributes": {"disamb": "1"},
                        "children": [
                            {"tag": "base", "text": base},
                            {"tag": "ctag", "text": tag},
                        ],
                    },
                ],
            }
        )
    children.insert(1, {"tag": "ns"})
    write_raw_jsonl(
        tmp_path / "raw",
        "ccpl",
        "a.xml",
        [
            {
                "record": {"tag": "sentence", "children": children},
                "dataset": "ccpl",
            }
        ],
        json_columns=["record"],
    )
    out = tmp_path / "00b"
    result = SourceWords.export(
        SourceWordsOptions(
            raw_dir=tmp_path / "raw",
            sources_dir=sources,
            output_dir=out,
            sources=("ccpl",),
        )
    )
    assert result.records == result.deferred == 1
    summary = load_yaml_mapping((out / "SUMMARY.yaml").read_text("utf-8"))
    tables = summary["tables"]["ccpl"]
    table = tables["a.xml"]["records"]
    assert table[SPARSE_COLUMNS_KEY] == list(SEGMENT_COLUMNS)
    assert not set(SEGMENT_COLUMNS) & set(table["columns"])
    assert not set(SEGMENT_COLUMNS) & set(table["json_columns"])
    assert not set(SEGMENT_COLUMNS) & set(table["token_rows"]["columns"])
    active = list(RawSource(out, "ccpl", tables).records("records"))
    assert build_token(active[0].cells)["children"][0]["text"] == "kot"
    deferred = (
        (out / "deferred" / "ccpl" / "records.tsv")
        .read_text("utf-8")
        .splitlines()
    )
    row = dict(
        zip(deferred[0].split("\t"), deferred[1].split("\t"), strict=True)
    )
    assert row["orth"] == '"kupiłam"'
    assert row["segments.orth"] == '["kupiła","m"]'
    assert row["segments.lex.base"] == '[["kupić"],["być"]]'
    assert row["segments.ns"] == "[true,false]"
    assert row[DEFER_REASON_COLUMN] == SPARSE_COLUMN_REASON
    assert row[DEFER_COLUMNS_COLUMN] == ",".join(SEGMENT_COLUMNS)
