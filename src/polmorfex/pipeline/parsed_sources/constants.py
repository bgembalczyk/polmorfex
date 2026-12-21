"""Constants of the ``parsed_sources`` stage."""

from polmorfex.pipeline.parsed_parquet import KEY_COLUMNS
from polmorfex.readers import Entry

COLUMNS = (*Entry._fields, *KEY_COLUMNS, "sources")
