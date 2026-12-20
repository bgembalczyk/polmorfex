"""Constants of the ``relations`` stage."""

from polmorfex.core.source_flags import Capability, sources_with
from polmorfex.pipeline.bucket_spill import PART_SEPARATOR

RELATIONS_FILENAME = "relations.tsv"


RELATION_COLUMNS = ("word", "other", "relation", "sources", "detail")


# The sources whose relations are read.
RELATION_SOURCES = sources_with(Capability.RELATIONS)


# Relations without a direction are stored once, in sorted order.
SYMMETRIC = frozenset({"family", "synonym", "antonym", "variant", "see_also"})


FLUSH_PAIRS = 200_000

__all__ = [
    "FLUSH_PAIRS",
    "PART_SEPARATOR",
    "RELATIONS_FILENAME",
    "RELATION_COLUMNS",
    "RELATION_SOURCES",
    "SYMMETRIC",
]
