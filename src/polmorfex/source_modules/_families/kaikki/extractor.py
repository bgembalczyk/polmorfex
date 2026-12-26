"""Kaikki extractor shared by the Kaikki Wiktionary sources (EN, PL)."""

import json
from itertools import chain
from typing import TYPE_CHECKING, cast

from polmorfex.core.io import escape, json_text
from polmorfex.pipeline.word_extraction.cells import cell_value
from polmorfex.pipeline.word_extraction.native import native_names

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from polmorfex.pipeline.source_words.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.record import Record
    from polmorfex.pipeline.word_extraction.word_table import WordTable

# Native list fields that explicitly name words. Other nested data
# remains attached to the headword in its original columns.
LINKS = (
    "forms",
    "derived",
    "related",
    "synonyms",
    "antonyms",
    "hypernyms",
    "hyponyms",
    "holonyms",
    "meronyms",
    "coordinate_terms",
    "descendants",
    "form_of",
    "alt_of",
)
KEEP = frozenset({"word", "lang", "lang_code", "pos", "pos_title"})
SENSE_FIELDS = {key: f"senses.{key}" for key in LINKS}


def _named_items(items: object) -> Iterator[tuple[str, dict[str, object]]]:
    """Yield ``(word, item)`` pairs of dict items that name a word."""
    for item in cast("Iterable[object]", items or ()):
        if not isinstance(item, dict):
            continue
        word = item.get("form") or item.get("word")
        if isinstance(word, str) and word:
            yield word, item


def _holder_links(
    holder: object,
    link_columns: tuple[str, ...],
) -> Iterator[tuple[str, str, dict[str, object]]]:
    """Yield ``(key, word, item)`` named by one holder's link lists."""
    for key in link_columns:
        values = cast("dict[str, object]", holder).get(key)
        for word, item in _named_items(values):
            yield key, word, item


def iter_kaikki_links(
    record: Record,
    link_columns: tuple[str, ...],
) -> Iterator[tuple[str, str, str, dict[str, object]]]:
    """Yield ``(word, position, field, item)`` of every linked word."""
    for key in link_columns:
        raw = record.cells.get(key)
        if raw:
            for word, item in _named_items(json.loads(raw)):
                yield word, "", key, item
    senses = cast(
        "list[object]",
        json.loads(record.cells.get("senses") or "[]") or [],
    )
    for position, holder in enumerate(senses, start=1):
        # Sense holders may name any link field, not only dump columns.
        for key, word, item in _holder_links(holder, LINKS):
            yield word, str(position), SENSE_FIELDS[key], item


def kaikki(source: RawSource, out: WordTable) -> None:
    """Export the headwords and linked words of a Kaikki dump."""
    tables = tuple(
        name
        for name in ("records", "inflected_forms", "declinable_forms")
        if any(name in file_tables for file_tables in source.files.values())
    )
    columns = tuple(
        dict.fromkeys(
            name for table in tables for name in source.columns(table)
        )
    )
    out.start(("headword", "sense_position", "item", *native_names(columns)))
    # Only link columns present in the dump can name linked words.
    link_columns = tuple(key for key in LINKS if key in columns)
    for record in chain.from_iterable(
        source.records(table) for table in tables
    ):
        headword = cell_value(record.cells["word"], json_cell=True)
        escaped = escape(headword)
        out.write(
            headword,
            record,
            "word",
            (escaped, "", "", *record.values_for(columns)),
        )
        minimal: tuple[str, ...] | None = None
        for word, position, field, item in iter_kaikki_links(
            record, link_columns
        ):
            if minimal is None:
                minimal = tuple(
                    record.cells.get(k, "") if k in KEEP else ""
                    for k in columns
                )
            out.write(
                word,
                record,
                field,
                (escaped, position, json_text(item), *minimal),
            )
