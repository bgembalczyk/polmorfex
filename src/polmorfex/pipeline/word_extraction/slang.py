"""Slang-dictionary extractors of the ``word_extraction`` stage."""

import html
import json
import re
from typing import TYPE_CHECKING

from polmorfex.core.io import escape, unescape
from polmorfex.pipeline.word_extraction.cells import cell_value
from polmorfex.pipeline.word_extraction.constants import TOKEN
from polmorfex.pipeline.word_extraction.native import native_names
from polmorfex.readers.texts import wordpress_tokens

if TYPE_CHECKING:
    from polmorfex.pipeline.word_extraction.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.word_table import WordTable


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
    """Export the tokens of the Psychatog paragraphs."""
    out.start(
        ("page_id", "paragraph", "strong", "token_index", "start", "end")
    )
    for record in source.records("paragraphs"):
        prefix = (record.cells["page_id"], record.cells["paragraph"])
        html_tokens = wordpress_tokens(unescape(record.cells["html"]))
        for index, entry in enumerate(html_tokens, start=1):
            out.write(
                entry.form,
                record,
                "html",
                (*prefix, "", str(index), "", ""),
            )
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
                ("", "", "", *record.values_for(columns)),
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
