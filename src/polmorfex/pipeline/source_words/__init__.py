"""Stage 00b: the Stage 00a tables, copied as tab-separated tables.

Every record of every table of a source becomes one row, with the cells
in the form that ``read_raw_records`` gives them: structured values as
compact JSON text, other values as escaped text, and a missing key as
an empty cell. Some sources are reshaped: ``lifted_tables`` drops
columns and gives the keys of JSON values columns of their own,
``ccpl_table`` spreads the tags of a CCPL sentence over columns, and
``token_rows`` replaces the row of a CCPL or NKJP1M sentence by a row
for each token. The words of the records are found in Stage 00c.
"""

from polmorfex.pipeline.source_words.constants import PARTITIONS, TSV_SUFFIX
from polmorfex.pipeline.source_words.dataclasses import (
    SourceWordsOptions,
    SourceWordsResult,
)
from polmorfex.pipeline.source_words.functions import (
    export_source,
    export_source_words,
    export_table,
    partition_name,
    table_rows,
)
from polmorfex.pipeline.source_words.registry import RESHAPED, TOKEN_ROWS
from polmorfex.pipeline.source_words.reshape import Reshape
from polmorfex.pipeline.source_words.table_writers import (
    TableWriters,
    deferred_summary,
    open_writer,
)

__all__ = [
    "PARTITIONS",
    "RESHAPED",
    "TOKEN_ROWS",
    "TSV_SUFFIX",
    "Reshape",
    "SourceWordsOptions",
    "SourceWordsResult",
    "TableWriters",
    "deferred_summary",
    "export_source",
    "export_source_words",
    "export_table",
    "open_writer",
    "partition_name",
    "table_rows",
]
