"""Tests of the zabawa_english_loans source package."""

from typing import TYPE_CHECKING

from polmorfex.readers import Entry
from tests.test_helpers import read

if TYPE_CHECKING:
    from pathlib import Path


def test_loan_variants_are_words_of_their_own(tmp_path: Path) -> None:
    """Phrases, models and token counts are not words."""
    entries = read(
        "zabawa_english_loans",
        tmp_path,
        "loan\tenglish_model\ttokens\n"
        "addon/add-on\taddon\t5\n"
        "auto-surf/auto surf\tautosurf\t3\n",
    )
    assert entries == [
        Entry(word, word, origin="en")
        for word in ("addon", "add-on", "auto-surf")
    ]
