"""The Stage 00b extractor of ``polish_youth_slang_classification``."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.word_extraction.cells import cell_value
from polmorfex.pipeline.word_extraction.native import native_names
from polmorfex.source_modules._families.token_corpora.constants import TOKEN

if TYPE_CHECKING:
    from polmorfex.pipeline.word_extraction.raw_source import RawSource
    from polmorfex.pipeline.word_extraction.word_table import WordTable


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
