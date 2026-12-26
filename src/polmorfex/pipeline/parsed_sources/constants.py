"""Constants of the ``parsed_sources`` stage."""

from polmorfex.pipeline.parsed_parquet import ENTRY_COLUMNS, KEY_COLUMNS

COLUMNS = (*ENTRY_COLUMNS, *KEY_COLUMNS, "sources")

__all__ = ["COLUMNS"]
