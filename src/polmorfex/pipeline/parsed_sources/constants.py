"""Constants of the ``parsed_sources`` stage."""

import re

from polmorfex.pipeline.parsed_parquet import KEY_COLUMNS
from polmorfex.readers import Entry

COLUMNS = (*Entry._fields, *KEY_COLUMNS, "sources")
ESCAPE = re.compile(r'[\x00-\x1f"\\]')
SAMPLE_MODULUS = 300
TSV_FILENAME = "entries.tsv"
REQUIRES_REFRESH = frozenset({"ccpl", "plwordnet", "psychatog_mtg_slang"})
