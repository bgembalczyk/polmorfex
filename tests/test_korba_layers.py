"""Tests for the tables of the layers of KORBA in Stage 00b."""

import json
from typing import TYPE_CHECKING, Any

import pytest

from polmorfex.core.io import dump_yaml, load_yaml
from polmorfex.pipeline.source_words import (
    SourceWordsOptions,
    export_source_words,
)
from polmorfex.pipeline.word_extraction import RawSource, korba_documents
from tests.test_base_lemmas_and_relations import write_manifest

if TYPE_CHECKING:
    from pathlib import Path

FILE = "korba_xml.zip"
LAYERS = ("ann_morphosyntax", "ann_segmentation", "text")


def row(document: str, layer: str, number: int) -> dict[str, Any]:
    """Return a Stage 00a KORBA row of a ``document``."""
    return {
        "member": f"TEI/{document}/{layer}.xml",
        "layer": f"{layer}.xml",
        "node_path": "0/1",
        "tag": "seg",
        "id": f"{layer}-{number}",
        "record": {"tag": "seg", "attributes": {}},
        "dataset": "korba",
    }


def export(tmp_path: Path, rows: list[dict[str, Any]]) -> tuple[Path, Any]:
    """Run Stage 00b over KORBA ``rows``."""
    raw = tmp_path / "raw"
    path = raw / "korba" / "records.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
    )
    table = {
        "path": path.relative_to(raw).as_posix(),
        "columns": list(rows[0]),
        "json_columns": ["record"],
    }
    (raw / "SUMMARY.yaml").write_text(
        dump_yaml({"tables": {"korba": {FILE: {"records": table}}}}),
        encoding="utf-8",
    )
    sources = tmp_path / "sources"
    write_manifest(sources / "lexical" / "korba", [FILE], "git")
    result = export_source_words(
        SourceWordsOptions(
            raw_dir=raw,
            sources_dir=sources,
            output_dir=tmp_path / "words",
            sources=("korba",),
        )
    )
    directory = result.summary_path.parent
    summary = load_yaml((directory / "SUMMARY.yaml").read_text("utf-8"))
    return directory, summary["tables"]["korba"]


ROWS = [
    row("a", "ann_morphosyntax", 1),
    row("a", "ann_morphosyntax", 2),
    row("a", "ann_segmentation", 1),
    row("a", "text", 1),
    row("b", "ann_morphosyntax", 3),
]


def test_each_layer_has_a_table_with_the_member(tmp_path: Path) -> None:
    """The rows are divided by layer, and keep their member."""
    directory, tables = export(tmp_path, ROWS)
    assert list(tables[FILE]) == list(LAYERS)
    rows = {layer: tables[FILE][layer]["rows"] for layer in LAYERS}
    assert rows == dict(zip(LAYERS, [3, 1, 1], strict=True))
    for layer in LAYERS:
        entry = tables[FILE][layer]
        assert entry["path"] == f"korba/{layer}.tsv"
        assert entry["columns"][:3] == ["member", "layer", "id"]
        header, *lines = (
            (directory / entry["path"]).read_text("utf-8").splitlines()
        )
        assert header.split("\t") == entry["columns"]
        assert {line.split("\t")[1] for line in lines} == {f"{layer}.xml"}
        assert (directory / "korba" / f"sample_{layer}.tsv").is_file()


def test_documents_get_the_rows_of_their_layers(tmp_path: Path) -> None:
    """A document may have no segmentation."""
    directory, tables = export(tmp_path, ROWS)
    documents = list(korba_documents(RawSource(directory, "korba", tables)))
    assert [
        ([r.cells["id"] for r in morphs], [r.cells["id"] for r in segments])
        for morphs, segments in documents
    ] == [
        (["ann_morphosyntax-1", "ann_morphosyntax-2"], ["ann_segmentation-1"]),
        (["ann_morphosyntax-3"], []),
    ]


def test_segmentation_without_morphosyntax_is_refused(
    tmp_path: Path,
) -> None:
    """A segmentation no morphosyntax document matches is refused."""
    rows = [row("a", "ann_morphosyntax", 1), row("b", "ann_segmentation", 2)]
    directory, tables = export(tmp_path, rows)
    with pytest.raises(ValueError, match="has no morphosyntax"):
        list(korba_documents(RawSource(directory, "korba", tables)))
