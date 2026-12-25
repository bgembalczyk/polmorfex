"""Adapter shared by the Wiktionary affix-list sources."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.lifted_tables.row import Row
from polmorfex.pipeline.normalized_words.functions import (
    records,
    text,
)
from polmorfex.pipeline.normalized_words.normalized import Normalized
from polmorfex.readers import Entry
from polmorfex.readers.base.entry import (
    AffixInfo,
    Relation,
)
from polmorfex.readers.lexical import wiktionary_affix_entries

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
    for row in records(rows):
        name = text(row, kind)
        examples = listed(text(row, "examples"))
        info = AffixInfo(
            name,
            row.get("kind") or kind,
            listed(text(row, "variants")),
            "" if text(row, "meaning_en") == "-" else text(row, "meaning_en"),
            "" if text(row, "meaning_pl") == "-" else text(row, "meaning_pl"),
            listed(text(row, "source_languages")),
            ""
            if text(row, "etymology_pl") == "-"
            else text(row, "etymology_pl"),
            examples,
            listed(text(row, "sources")),
        )
        yield Normalized(
            Entry("", affix=f"{name}:{kind}", affix_info=info),
            Row({**row, "source_field": kind}),
        )
        for entry in wiktionary_affix_entries(
            name, text(row, "examples"), kind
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
