"""Stage 00a export of the password-protected BAN-PL archive."""

import csv
import io
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import zipfile
    from pathlib import Path

    from polmorfex.pipeline.raw_sources.tables import Tables


def export_ban_pl_archive(
    tables: Tables, path: Path, archive: zipfile.ZipFile
) -> None:
    """Export the CSV; the password is in ``password.txt`` beside it."""
    password = (
        path.with_name("password.txt")
        .read_text(encoding="utf-8")
        .strip()
        .encode()
    )
    with archive.open("BAN-PL.csv", pwd=password) as raw:
        rows = csv.reader(io.TextIOWrapper(raw, encoding="utf-8", newline=""))
        columns = next(rows)
        table = tables.jsonl("records", columns)
        for row in rows:
            if len(row) != len(columns):
                msg = "Malformed BAN-PL CSV row"
                raise ValueError(msg)
            tables.row(table, row)
