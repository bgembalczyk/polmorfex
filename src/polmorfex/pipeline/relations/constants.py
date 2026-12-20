"""Constants of the ``relations`` stage."""

from polmorfex.core.source_flags import Capability, sources_with

RELATIONS_FILENAME = "relations.tsv"


RELATION_COLUMNS = ("word", "other", "relation", "sources", "detail")


# The sources whose relations are read.
RELATION_SOURCES = sources_with(Capability.RELATIONS)


# Relations without a direction are stored once, in sorted order.
SYMMETRIC = frozenset({"family", "synonym", "antonym", "variant", "see_also"})


PART_SEPARATOR = "\x1e"


FLUSH_PAIRS = 200_000
