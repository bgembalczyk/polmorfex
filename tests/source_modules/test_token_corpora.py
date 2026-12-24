"""Tests of the token corpora family."""

from functools import partial
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest

from polmorfex.core.source_flags import SPECS_BY_ID, SourceSpec
from polmorfex.pipeline.word_extraction import RawSource, extract_words
from polmorfex.pipeline.word_extraction.registry import SOURCE_READERS
from polmorfex.readers.registry import READERS_BY_ID
from polmorfex.source_modules._families.token_corpora.extractor import (
    token_words,
)
from tests.test_helpers import SENTENCE, export, load_yaml_mapping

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
