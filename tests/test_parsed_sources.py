"""Tests for the Stage 00b source exports."""

from polmorfex.core.word_readers import Entry
from polmorfex.pipeline.parsed_sources import _decode, _encode


def test_entry_export_round_trips_source_values() -> None:
    """Tabs, quotes, line breaks and grouped lemmas stay lossless."""
    entry = Entry(
        'słowo\n"\\',
        "lemat",
        "subst",
        qualifiers="a\tb",
        token=True,
        links=(("kot", "kotek", "family"),),
        inflection=(("lemat", "inny"), 2, "subst"),
    )
    row = "\t".join(_encode(entry, "sgjp"))
    assert "\n" not in row
    assert _decode(row) == entry
