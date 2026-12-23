"""Tests of the eight_tags source package."""

from typing import TYPE_CHECKING

from tests.test_helpers import read

if TYPE_CHECKING:
    from pathlib import Path


def test_8tags_reads_every_split(tmp_path: Path) -> None:
    """Only the sentences are text."""
    entries = read(
        "8tags",
        tmp_path,
        '{"sentence": "raz", "label": "x"}',
        '{"sentence": "dwa"}',
        '{"sentence": "trzy"}',
    )
    assert [entry.form for entry in entries] == ["raz", "dwa", "trzy"]
