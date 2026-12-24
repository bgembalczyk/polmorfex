"""Stage 00a export of the MTG sociolect dictionary."""

from typing import TYPE_CHECKING

from polmorfex.source_modules.mtg_sociolect_wojcik.constants import MTG_ENTRY

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.raw_sources.tables import Tables


def export_mtg_dictionary(tables: Tables, path: Path) -> None:
    """Export the MTG dictionary only as its entries."""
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
