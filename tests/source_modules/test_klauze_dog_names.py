"""Tests of the klauze_dog_names source package."""

from typing import TYPE_CHECKING

from polmorfex.readers import Entry
from tests.test_helpers import read

if TYPE_CHECKING:
    from pathlib import Path


def test_dog_names_carry_their_suffix(tmp_path: Path) -> None:
    """The breed named in the gloss is not a word of the list."""
    entries = read(
        "klauze_dog_names",
        tmp_path,
        "derivative\tgloss\ttype\taffix\nchowek\tchow-chow\tx\t-ek\n"
        "bigielek\tbeagle\tsufiksacja\t-ek\n",
    )
    assert entries == [
        Entry("chowek", "chowek", qualifiers="slang", affix="ek:suffix"),
        Entry(
            "bigielek",
            "bigielek",
            qualifiers="slang",
            affix="ek:suffix",
            links=(("bigielek", "beagle", "derivation"),),
        ),
    ]
