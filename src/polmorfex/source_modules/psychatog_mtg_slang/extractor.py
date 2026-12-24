"""The Stage 00b extractor of ``psychatog_mtg_slang``."""

import html
import json
import re
from typing import TYPE_CHECKING

from polmorfex.core.io import escape, unescape
from polmorfex.source_modules._families.token_corpora.constants import TOKEN
from polmorfex.source_modules.psychatog_mtg_slang.functions import (
    wordpress_tokens,
)

if TYPE_CHECKING:
    from polmorfex.pipeline.word_extraction.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.word_table import WordTable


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
