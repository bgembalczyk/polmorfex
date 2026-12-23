"""Text exporters of the ``raw_sources`` stage."""

from typing import TYPE_CHECKING

from polmorfex.pipeline.raw_sources.hooks import TEXT_EXPORTERS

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
    """Export a text file with the exporter of its source."""
    exporter = TEXT_EXPORTERS.get(tables.source)
    if exporter is not None:
        exporter(tables, path)
        return
    with path.open(encoding="utf-8") as handle:
        text_lines(tables, handle)
