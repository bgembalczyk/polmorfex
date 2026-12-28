"""Functions of the ``source_words`` table writers."""

from polmorfex.pipeline.kaikki_en_cleanup import ALTERNATIVES_TABLE
from polmorfex.pipeline.source_words.table_writers.constants import (
    ITEM_TABLE_COLUMNS,
)
from polmorfex.pipeline.source_words.table_writers.paradigms import (
    Paradigms,
)


def item_columns(part: str, table: str) -> list[str]:
    """Return the header of a table of deferred items of ``part``."""
    columns = list(ITEM_TABLE_COLUMNS[table])
    if table == ALTERNATIVES_TABLE:
        columns[0] = Paradigms.alternatives_key(part)
    return columns
