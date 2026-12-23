"""Tests of the psychatog_mtg_slang source package."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.raw_sources import (
    RawSourcesOptions,
    export_raw_sources,
)
from tests.test_helpers import read_jsonl, write_manifest

if TYPE_CHECKING:
    from pathlib import Path

from typing import TYPE_CHECKING

from polmorfex.readers import Entry
from tests.test_helpers import read

if TYPE_CHECKING:
    from pathlib import Path


def test_wordpress_page_is_read_without_markup(tmp_path: Path) -> None:
    """Inline tags keep a word whole."""
    entries = read(
        "psychatog_mtg_slang",
        tmp_path,
        '{"content": {"rendered":'
        ' "<p>Ag<strong>gro</strong></p><p>deck</p>"}}',
    )
    assert entries == [Entry("Aggro", token=True), Entry("deck", token=True)]


def test_psychatog_exports_paragraphs_without_the_page_record(
    tmp_path: Path,
) -> None:
    """The page id, date and title are not data; the paragraphs are."""
    sources = tmp_path / "sources"
    page_id = 7
    page = sources / "texts" / "psychatog_mtg_slang"
    write_manifest(page, ["page.json"], "git")
    (page / "page.json").write_text(
        '{"id": 7, "modified": "2023-01-01", "title": {"rendered": "T"},'
        ' "content": {"rendered": "<h1>Naglowek</h1><p>Ag<strong>gro</strong>'
        '</p><p>deck</p>"}}',
        encoding="utf-8",
    )
    result = export_raw_sources(
        RawSourcesOptions(
            sources_dir=sources,
            output_dir=tmp_path / "raw",
            workers=1,
            source_ids=frozenset({"psychatog_mtg_slang"}),
        )
    )
    directory = result.summary_path.parent / "psychatog_mtg_slang"
    assert not (directory / "records.jsonl").exists()
    rows = read_jsonl(directory / "paragraphs.jsonl")
    assert [row["text"] for row in rows] == ["Aggro", "deck"]
    assert {row["page_id"] for row in rows} == {page_id}
