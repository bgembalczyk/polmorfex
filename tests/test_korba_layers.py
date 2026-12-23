"""Tests for the tables of the layers of KORBA in Stage 00b."""

from typing import TYPE_CHECKING

import pytest

from polmorfex.pipeline.word_extraction import RawSource
from polmorfex.source_modules.korba.extractor import korba_documents
from tests.test_helpers import (
    FILE,
    LAYERS,
    ROWS,
    korba_export,
    row,
)

if TYPE_CHECKING:
    from pathlib import Path


def test_each_layer_has_a_table_with_the_member(tmp_path: Path) -> None:
    """The rows are divided by layer, and keep their member."""
    directory, tables = korba_export(tmp_path, ROWS)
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
    directory, tables = korba_export(tmp_path, ROWS)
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
    directory, tables = korba_export(tmp_path, rows)
    with pytest.raises(ValueError, match="has no morphosyntax"):
        list(korba_documents(RawSource(directory, "korba", tables)))
