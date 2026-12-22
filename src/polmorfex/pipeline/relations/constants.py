"""Constants of the ``relations`` stage."""

import pyarrow as pa

from polmorfex.core.constants import SYMMETRIC_RELATIONS
from polmorfex.core.source_flags import Capability, sources_with
from polmorfex.pipeline.constants import PART_SEPARATOR

RELATIONS_FILENAME = "relations.tsv"


RELATION_COLUMNS = ("word", "other", "relation", "sources", "detail")


# The sources whose relations are read.
RELATION_SOURCES = sources_with(Capability.RELATIONS)


# Relations without a direction are stored once, in sorted order.
SYMMETRIC = SYMMETRIC_RELATIONS


FLUSH_PAIRS = 200_000


RELATION_SPILL_SCHEMA = pa.schema(
    [
        pa.field("word", pa.string(), nullable=False),
        pa.field("other", pa.string(), nullable=False),
        pa.field("relation", pa.string(), nullable=False),
        pa.field("name", pa.string(), nullable=False),
        pa.field("is_detail", pa.bool_(), nullable=False),
    ]
)


__all__ = [
    "FLUSH_PAIRS",
    "PART_SEPARATOR",
    "RELATIONS_FILENAME",
    "RELATION_COLUMNS",
    "RELATION_SOURCES",
    "RELATION_SPILL_SCHEMA",
    "SYMMETRIC",
]
