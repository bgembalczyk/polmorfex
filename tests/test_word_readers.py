"""Tests for the readers of sources used only by the word list."""

from typing import TYPE_CHECKING

from polmorfex.core.word_readers import _OTHER_SOURCES, Entry

if TYPE_CHECKING:
    from pathlib import Path


def _read(source_id: str, tmp_path: Path, *contents: str) -> list[Entry]:
    names, reader = _OTHER_SOURCES[source_id]
    paths = []
    for name, content in zip(names, contents, strict=True):
        paths.append(tmp_path / name)
        paths[-1].write_text(content, encoding="utf-8")
    return list(reader(tuple(paths)))


def test_vulgarisms_are_marked(tmp_path: Path) -> None:
    """Every line of the list is a vulgar form."""
    entries = _read("ban_pl_vulgarisms", tmp_path, "chuj\nchuja\n")
    assert entries == [
        Entry("chuj", qualifiers="wulg."),
        Entry("chuja", qualifiers="wulg."),
    ]
