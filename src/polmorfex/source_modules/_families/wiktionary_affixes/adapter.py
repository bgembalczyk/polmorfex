"""Adapter shared by the Wiktionary affix-list sources."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words.normalized import Normalized
from polmorfex.readers import Entry
from polmorfex.readers.base.entry import (
    AffixInfo,
    Relation,
)
from polmorfex.source_modules._families.wiktionary_affixes.entries import (
    wiktionary_affix_entries,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator


def listed(value: str) -> tuple[str, ...]:
    """Split a comma-separated cell; ``-`` and nothing are no values."""
    return tuple(
        item
        for item in (part.strip() for part in value.split(","))
        if item and item != "-"
    )


def affixes(rows: Iterable[Row], kind: str) -> Iterator[Normalized]:
    """Normalize the affixes of a Wiktionary list and their examples.

    An affix is a row of its own, even if it has no example; it has no
    form, as it is not a word.
    """
    for row in Row.records(rows):
        name = row.text(kind)
        examples = listed(row.text("examples"))
        info = AffixInfo(
            name,
            row.get("kind") or kind,
            listed(row.text("variants")),
            "" if row.text("meaning_en") == "-" else row.text("meaning_en"),
            "" if row.text("meaning_pl") == "-" else row.text("meaning_pl"),
            listed(row.text("source_languages")),
            ""
            if row.text("etymology_pl") == "-"
            else row.text("etymology_pl"),
            examples,
            listed(row.text("sources")),
        )
        yield Normalized(
            Entry("", affix=f"{name}:{kind}", affix_info=info),
            Row({**row, "source_field": kind}),
        )
        for entry in wiktionary_affix_entries(
            name, row.text("examples"), kind
        ):
            yield Normalized(
                entry._replace(
                    relations=(
                        Relation(
                            entry.form,
                            name,
                            "affix",
                            source="examples",
                            direction="forward",
                        ),
                    )
                ),
                Row({**row, "source_field": "examples"}),
            )
