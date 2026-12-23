"""Source adapters for the Stage 00c word normalizers."""

from typing import TYPE_CHECKING

from polmorfex.core.constants import MORFEUSZ_COLUMNS
from polmorfex.pipeline.normalized_words.functions import (
    json_fields,
    records,
    text,
)
from polmorfex.readers import Entry
from polmorfex.readers.base import slang_headword, tokens
from polmorfex.readers.base.entry import (
    AffixInfo,
    Relation,
)
from polmorfex.readers.lexical import (
    TabReader,
    kaikki_entries,
    wiktionary_affix_entries,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.pipeline.types import Normalized, Row
    from polmorfex.source_modules.kaikki_enwiktionary.reader import (
        KaikkiEnWiktionaryReader,
    )
    from polmorfex.source_modules.kaikki_plwiktionary.reader import (
        KaikkiPlWiktionaryReader,
    )


def morfeusz(row: Row) -> Iterator[Entry]:
    """Parse a Morfeusz row into an entry."""
    yield TabReader.parse_entry([text(row, key) for key in MORFEUSZ_COLUMNS])


def kaikki(
    rows: Iterable[Row],
    reader: type[KaikkiPlWiktionaryReader | KaikkiEnWiktionaryReader],
) -> Iterator[Normalized]:
    """Normalize the rows of a Kaikki Wiktionary dump."""
    for row in records(rows):
        for entry, field in kaikki_entries(
            json_fields(row), reader.form_source, reader.lists
        ):
            yield entry, {**row, "source_field": field}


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
        yield (
            Entry("", affix=f"{name}:{kind}", affix_info=info),
            {**row, "source_field": kind},
        )
        for entry in wiktionary_affix_entries(
            name, text(row, "examples"), kind
        ):
            yield (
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
                {**row, "source_field": "examples"},
            )


def slang(row: Row) -> Iterator[Entry]:
    """Parse a slang headword row into entries."""
    yield from slang_headword(text(row, "word"))


def token(row: Row) -> Iterator[Entry]:
    """Parse the tokens of the word of ``row``."""
    yield from tokens(text(row, "word"))
