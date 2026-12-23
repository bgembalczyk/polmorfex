"""The Stage 00b extractor of ``ccpl``."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.word_extraction.cells import json_text
from polmorfex.pipeline.word_extraction.xml_nodes import children, text
from polmorfex.source_modules.ccpl.table import build_token

if TYPE_CHECKING:
    from polmorfex.pipeline.word_extraction.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.word_table import WordTable


def ccpl(source: RawSource, out: WordTable) -> None:
    """Export the words of the CCPL documents, a row for each token."""
    out.start(("analyses", "token_record", "ns"))
    for record in source.records("records"):
        token = build_token(record.cells)
        orth = children(token, "orth")
        out.write(
            text(orth[0]) if orth else "",
            record,
            "tok.orth",
            (
                json_text(children(token, "lex")),
                json_text(token),
                record.cells["ns"],
            ),
        )
