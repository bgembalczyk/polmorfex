"""Text exporters of the ``raw_sources`` stage."""

from typing import TYPE_CHECKING

from polmorfex.readers import MTG_ENTRY

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from polmorfex.pipeline.raw_sources.tables import Tables


def text_lines(tables: Tables, lines: Iterable[str]) -> None:
    """Export ``lines`` as the numbered ``lines`` table."""
    table = tables.jsonl("lines", ("line", "text"))
    for number, line in enumerate(lines, start=1):
        tables.row(table, (number, line.rstrip("\r\n")))


def export_text(tables: Tables, path: Path) -> None:
    """Export a text file; the MTG dictionary only as its entries."""
    if tables.source != "mtg_sociolect_wojcik":
        with path.open(encoding="utf-8") as handle:
            text_lines(tables, handle)
    else:
        text = path.read_text(encoding="utf-8")
        entries = list(MTG_ENTRY.finditer(text))
        table = tables.jsonl(
            "dictionary_entries", ("headword", "header", "entry_text")
        )
        for number, entry in enumerate(entries):
            end = (
                entries[number + 1].start()
                if number + 1 < len(entries)
                else len(text)
            )
            header = entry.group().removesuffix("\u2018").rstrip()
            tables.row(
                table,
                (
                    header.split(maxsplit=1)[0],
                    header,
                    text[entry.start() : end],
                ),
            )
