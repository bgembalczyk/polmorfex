"""Stage 00a export of the Polish WFN archive."""

import io
from typing import TYPE_CHECKING

from polmorfex.pipeline.polish_wfn.constants import WFN_MEMBER
from polmorfex.pipeline.raw_sources.tabular import tabular

if TYPE_CHECKING:
    import zipfile
    from pathlib import Path

    from polmorfex.pipeline.raw_sources.tables import Tables

WFN_RAW_COLUMNS = ("node_id", "word", "field_3", "field_4", "parent_id")


def export_wfn_archive(
    tables: Tables, path: Path, archive: zipfile.ZipFile
) -> None:
    """Export the data file; the README and licenses are not data."""
    del path
    with archive.open(WFN_MEMBER) as raw:
        tabular(
            tables,
            io.TextIOWrapper(raw, encoding="utf-8"),
            WFN_RAW_COLUMNS,
        )
