"""Polish WFN extractor of the ``word_extraction`` stage."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.word_extraction.cells import unescape
from polmorfex.pipeline.word_extraction.native import cells, native_names

if TYPE_CHECKING:
    from polmorfex.pipeline.word_extraction.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.word_table import WordTable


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
