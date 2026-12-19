"""PDF exporters of the ``raw_sources`` stage."""

import shutil
import subprocess
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from polmorfex.pipeline.raw_sources.tables import Tables


def pdf_command(command: str, args: list[str]) -> str:
    """Run the Poppler ``command`` and return its output."""
    executable = shutil.which(command)
    if executable is None:
        msg = f"Stage 00a requires Poppler ({command}) to extract PDFs"
        raise FileNotFoundError(msg)
    return subprocess.run(  # noqa: S603
        [executable, *args], check=True, capture_output=True, encoding="utf-8"
    ).stdout


def export_pdf(tables: Tables, path: Path) -> None:
    """Export the text of a PDF file page by page."""
    text = pdf_command(
        "pdftotext", ["-layout", "-enc", "UTF-8", str(path), "-"]
    )
    table = tables.jsonl("page_lines", ("page", "line", "text"))
    for page, page_text in enumerate(
        text.removesuffix("\f").split("\f"), start=1
    ):
        for number, line in enumerate(page_text.splitlines(), start=1):
            tables.row(table, (page, number, line))
    info = tables.jsonl("metadata", ("field", "value"))
    for line in pdf_command("pdfinfo", ["-isodates", str(path)]).splitlines():
        key, _, value = line.partition(":")
        tables.row(info, (key, value.strip()))
