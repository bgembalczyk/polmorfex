"""Split Stage 02 pairs into disjoint tables and queues."""

from polmorfex.pipeline.relation_partition.constants import (
    LEMMA_POS_FLAGS,
    NON_DICT_SOURCES,
)
from polmorfex.pipeline.relation_partition.deferred_row import (
    DeferredRow,
)
from polmorfex.pipeline.relation_partition.deriv_meta import (
    DerivMeta,
)
from polmorfex.pipeline.relation_partition.functions import (
    collect_related_words,
    format_identity_pos,
    is_abbreviation_only,
    is_proper_name_only,
    partition_word_relations,
)
from polmorfex.pipeline.relation_partition.partitioned_relations import (
    PartitionedRelations,
)

__all__ = [
    "LEMMA_POS_FLAGS",
    "NON_DICT_SOURCES",
    "DeferredRow",
    "DerivMeta",
    "PartitionedRelations",
    "collect_related_words",
    "format_identity_pos",
    "is_abbreviation_only",
    "is_proper_name_only",
    "partition_word_relations",
]
