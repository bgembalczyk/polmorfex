"""Tests of the it_english_borrowings source package."""

from typing import TYPE_CHECKING

from polmorfex.readers import Entry
from tests.test_helpers import read

if TYPE_CHECKING:
    from pathlib import Path


def test_it_borrowings_skip_the_english_terms(tmp_path: Path) -> None:
    """Only polonized spellings are marked as borrowed."""
    entries = read(
        "it_english_borrowings",
        tmp_path,
        "english\tpolonized\tpolish_equivalent\n"
        "background\tbegrand, bekgrand?\tt\u0142o/dalszy plan\n",
    )
    assert entries == [
        Entry(
            "begrand",
            "begrand",
            origin="en",
            links=(("begrand", "t\u0142o", "synonym"),),
        ),
        Entry(
            "bekgrand",
            "bekgrand",
            origin="en",
            links=(("bekgrand", "t\u0142o", "synonym"),),
        ),
        Entry("t\u0142o"),
    ]
