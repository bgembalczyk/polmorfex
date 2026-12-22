"""Kaikki extractor of the ``word_extraction`` stage."""

import json
from typing import TYPE_CHECKING

from polmorfex.core.io import escape
from polmorfex.pipeline.word_extraction.cells import cell_value, json_text
from polmorfex.pipeline.word_extraction.native import native_names

if TYPE_CHECKING:
    from polmorfex.pipeline.word_extraction.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.word_table import WordTable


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
    # Native list fields that explicitly name words. Other nested data
    # remains attached to the headword in its original columns.
    links = (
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
    keep = {"word", "lang", "lang_code", "pos", "pos_title"}
    for table in tables:
        for record in source.records(table):
            headword = cell_value(record.cells["word"], json_cell=True)
            out.write(
                headword,
                record,
                "word",
                (escape(headword), "", "", *record.values_for(columns)),
            )
            minimal = tuple(
                record.cells.get(k, "") if k in keep else "" for k in columns
            )
            top = {
                key: json.loads(record.cells[key])
                for key in links
                if record.cells.get(key)
            }
            senses = json.loads(record.cells.get("senses") or "[]") or []
            for position, holder in enumerate((top, *senses)):
                for key in links:
                    for item in holder.get(key) or []:
                        if not isinstance(item, dict):
                            continue
                        word = item.get("form") or item.get("word")
                        if isinstance(word, str) and word:
                            field = f"senses.{key}" if position else key
                            out.write(
                                word,
                                record,
                                field,
                                (
                                    escape(headword),
                                    str(position) if position else "",
                                    json_text(item),
                                    *minimal,
                                ),
                            )
