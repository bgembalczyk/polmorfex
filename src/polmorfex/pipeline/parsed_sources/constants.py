"""Constants of the ``parsed_sources`` stage."""

from polmorfex.pipeline.parsed_parquet import ENTRY_COLUMNS, KEY_COLUMNS

COLUMNS = (*ENTRY_COLUMNS, *KEY_COLUMNS, "sources")

# Sources temporarily copied verbatim from Stage 00b into Stage 00c.
COPIED_SOURCES: frozenset[str] = frozenset(
    {
        "ccpl",
        "morphynet",
        "polish_wfn",
        "unisegments_metamorphosis",
    }
)

__all__ = ["COLUMNS", "COPIED_SOURCES"]
