"""Tests of the wiktionary_prefixes source package."""

from typing import TYPE_CHECKING

from polmorfex.readers import Entry
from tests.test_helpers import read

if TYPE_CHECKING:
    from pathlib import Path


def test_affix_examples_are_words_and_affixes_are_not(tmp_path: Path) -> None:
    """The listed affix only annotates its example words."""
    entries = read(
        "wiktionary_prefixes",
        tmp_path,
        "prefix\texamples\na\taspo\u0142eczny,atypowy\naktyno\t-\n",
    )
    assert entries == [
        Entry("aspo\u0142eczny", affix="a:prefix"),
        Entry("atypowy", affix="a:prefix"),
    ]
