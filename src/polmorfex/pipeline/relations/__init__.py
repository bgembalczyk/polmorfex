"""Relations between the words of Stage 01, one row per pair and kind.

Workers gather ``(word, other, relation)`` per input and spill them
into buckets by word; each bucket is merged and sorted on its own. The
tables that later stages read are built apart from this one.
"""

from polmorfex.pipeline.relations.constants import (
    FLUSH_PAIRS,
    PART_SEPARATOR,
    RELATION_COLUMNS,
    RELATION_SOURCES,
    RELATIONS_FILENAME,
    SYMMETRIC,
)
from polmorfex.pipeline.relations.functions import (
    build_relations,
    dump,
    entry_details,
    entry_relations,
    merge,
    merge_relation_buckets,
    record_batch_relations,
    rows,
    spill,
    spill_batches,
    write_outside_log,
)
from polmorfex.pipeline.relations.relations import (
    Relations,
)

__all__ = [
    "FLUSH_PAIRS",
    "PART_SEPARATOR",
    "RELATIONS_FILENAME",
    "RELATION_COLUMNS",
    "RELATION_SOURCES",
    "SYMMETRIC",
    "Relations",
    "build_relations",
    "dump",
    "entry_details",
    "entry_relations",
    "merge",
    "merge_relation_buckets",
    "record_batch_relations",
    "rows",
    "spill",
    "spill_batches",
    "write_outside_log",
]
