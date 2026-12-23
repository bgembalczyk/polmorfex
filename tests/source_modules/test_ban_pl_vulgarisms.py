"""Tests of the ban_pl_vulgarisms source package."""

from typing import TYPE_CHECKING

from polmorfex.readers import Entry
from tests.test_helpers import read

if TYPE_CHECKING:
    from pathlib import Path


def test_vulgarisms_are_marked(tmp_path: Path) -> None:
    """Every line of the list is a vulgar form."""
    entries = read("ban_pl_vulgarisms", tmp_path, "chuj\nchuja\n")
    assert entries == [
        Entry("chuj", qualifiers="wulg."),
        Entry("chuja", qualifiers="wulg."),
    ]
