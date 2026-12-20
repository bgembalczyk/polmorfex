"""Read the words of the sources parsed by shared helper functions."""

import html
import json
import re
from typing import TYPE_CHECKING

from polmorfex.pipeline.source_words.constants import TOKEN
from polmorfex.pipeline.source_words.functions import (
    cell_value,
    cells,
    escape,
    json_text,
    native_names,
    unescape,
)
from polmorfex.readers.texts import wordpress_tokens

if TYPE_CHECKING:
    from polmorfex.pipeline.source_words.dataclasses import RawSource
    from polmorfex.pipeline.source_words.word_table import WordTable


def nkjp(source: RawSource, out: WordTable) -> None:
    """Export the tokens of the NKJP1M records."""
    columns = tuple(
        name for name in source.columns("records") if name != "tokens"
    )
    out.start(("token_index", *native_names(columns)))
    for record in source.records("records"):
        cells = {
            key: json.loads(value)
            for key, value in record.cells.items()
            if key != "dataset" and value
        }
        tokens = cells["tokens"]
        for i, word in enumerate(tokens):
            values = []
            for column in columns:
                value = cells.get(column)
                if isinstance(value, list) and len(value) == len(tokens):
                    value = value[i]
                values.append(json_text(value) if column in cells else "")
            out.write(word, record, "tokens", (str(i + 1), *values))


def kaikki(source: RawSource, out: WordTable) -> None:
    """Export the headwords and linked words of a Kaikki dump."""
    columns = source.columns("records")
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
        "proverbs",
        "translations",
        "form_of",
        "alt_of",
    )
    keep = {"word", "lang", "lang_code", "pos", "pos_title"}
    for record in source.records("records"):
        headword = cell_value(record.cells["word"], json_cell=True)
        out.write(
            headword,
            record,
            "word",
            (escape(headword), "", "", *cells(record, columns)),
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


def wfn(source: RawSource, out: WordTable) -> None:
    """Export the words of Polish WFN with their parents."""
    columns = source.columns("records")
    nodes = {
        record.cells["node_id"]: record.cells["word"]
        for record in source.records("records")
    }
    out.start((*native_names(columns), "parent_word"))
    for record in source.records("records"):
        word = unescape(record.cells["word"])
        out.write(
            word,
            record,
            "word",
            (
                *cells(record, columns),
                nodes.get(record.cells["parent_id"], ""),
            ),
        )


def mtg(source: RawSource, out: WordTable) -> None:
    """Export the tokens of the MTG dictionary entries."""
    out.start(
        ("headword", "header", "entry_text", "token_index", "start", "end")
    )
    for record in source.records("dictionary_entries"):
        headword = unescape(record.cells["headword"])
        prefix = (record.cells["headword"], record.cells["header"])
        out.write(
            headword,
            record,
            "headword",
            (*prefix, record.cells["entry_text"], "", "", ""),
        )
        for index, match in enumerate(
            TOKEN.finditer(unescape(record.cells["entry_text"])), start=1
        ):
            out.write(
                match.group(),
                record,
                "entry_text",
                (
                    *prefix,
                    "",
                    str(index),
                    str(match.start()),
                    str(match.end()),
                ),
            )


def psych(source: RawSource, out: WordTable) -> None:
    """Export the tokens of the Psychatog pages."""
    out.start(
        ("page_id", "paragraph", "strong", "token_index", "start", "end")
    )
    for record in source.records("records"):
        body = json.loads(record.cells["content"])["rendered"]
        for index, entry in enumerate(wordpress_tokens(body), start=1):
            out.write(
                entry.form,
                record,
                "content.rendered",
                (record.cells.get("id", ""), "", "", str(index), "", ""),
            )
    for record in source.records("paragraphs"):
        prefix = (record.cells["page_id"], record.cells["paragraph"])
        for strong in json.loads(record.cells["strong"] or "[]"):
            word = html.unescape(re.sub(r"<[^>]+>", "", strong))
            if word:
                out.write(
                    word,
                    record,
                    "strong",
                    (*prefix, escape(strong), "", "", ""),
                )
        text = unescape(record.cells["text"])
        for index, match in enumerate(TOKEN.finditer(text), start=1):
            out.write(
                match.group(),
                record,
                "text",
                (
                    *prefix,
                    "",
                    str(index),
                    str(match.start()),
                    str(match.end()),
                ),
            )


def youth(source: RawSource, out: WordTable) -> None:
    """Export the headwords of the youth-slang records."""
    columns = source.columns("records")
    out.start(("token_index", "start", "end", *native_names(columns)))
    for record in source.records("records"):
        headword = cell_value(record.cells["słowo slangowe"], json_cell=True)
        if headword:
            out.write(
                headword,
                record,
                "słowo slangowe",
                ("", "", "", *cells(record, columns)),
            )
        metadata = tuple(
            record.cells.get(name, "")
            if name not in {"tekst", "znaczenie wyrazów slangowych"}
            else ""
            for name in columns
        )
        text = cell_value(record.cells["tekst"], json_cell=True)
        for index, match in enumerate(TOKEN.finditer(text), start=1):
            out.write(
                match.group(),
                record,
                "tekst",
                (str(index), str(match.start()), str(match.end()), *metadata),
            )
