"""Stage 00a export of the Polish WFN archive."""

import io
from typing import TYPE_CHECKING

from polmorfex.source_modules.polish_wfn.constants import (
    WFN_MEMBER,
    WFN_RAW_COLUMNS,
)

if TYPE_CHECKING:
    import zipfile
    from pathlib import Path

    from polmorfex.pipeline.raw_sources.tables import Tables


def export_wfn_archive(
    tables: Tables, path: Path, archive: zipfile.ZipFile
) -> None:
    """Export the data file; the README and licenses are not data."""
    del path
    with archive.open(WFN_MEMBER) as raw:
        tables.tabular(
            io.TextIOWrapper(raw, encoding="utf-8"), WFN_RAW_COLUMNS
        )
