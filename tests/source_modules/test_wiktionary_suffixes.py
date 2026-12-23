"""Tests of the wiktionary_suffixes source package."""

from typing import TYPE_CHECKING

from polmorfex.readers import Entry
from tests.test_helpers import read

if TYPE_CHECKING:
    from pathlib import Path


def test_suffix_examples_name_their_suffix(tmp_path: Path) -> None:
    """Rows without examples give nothing."""
    entries = read(
        "wiktionary_suffixes",
        tmp_path,
        "suffix\tkind\texamples\nka\tsuffix\tkotka\nach\tsuffix_form\t-\n",
    )
    assert entries == [Entry("kotka", affix="ka:suffix")]
