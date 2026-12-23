"""Unified word-to-morph decompositions and morph inventories."""

from polmorfex.pipeline.morph_inventory.constants import (
    EMPTY_ID,
    EMPTY_INFL,
    WORD_MORPHS_COLUMNS,
)
from polmorfex.pipeline.morph_inventory.dataclasses import (
    MorphInventoryOptions,
)
from polmorfex.pipeline.morph_inventory.digests import (
    upstream_digests,
)
from polmorfex.pipeline.morph_inventory.functions import (
    build_morph_inventory,
)
from polmorfex.pipeline.morph_inventory.infl_seg_row import InflSegRow
from polmorfex.pipeline.morph_inventory.loading import (
    clean_tags,
    find_seen_deriv_in_infl,
    iter_relation_infl_meta,
    load_base_lemma_masks,
    load_deriv_meta,
    load_identity_meta,
    read_split_map,
)
from polmorfex.pipeline.morph_inventory.morph_inventory_result import (
    MorphInventoryResult,
)
from polmorfex.pipeline.morph_inventory.streaming import (
    iter_merged_word_records,
    merge_word_streams,
    stream_word_morphs,
)
from polmorfex.pipeline.morph_inventory.upstream_context import UpstreamContext

__all__ = [
    "EMPTY_ID",
    "EMPTY_INFL",
    "WORD_MORPHS_COLUMNS",
    "InflSegRow",
    "MorphInventoryOptions",
    "MorphInventoryResult",
    "UpstreamContext",
    "build_morph_inventory",
    "clean_tags",
    "find_seen_deriv_in_infl",
    "iter_merged_word_records",
    "iter_relation_infl_meta",
    "load_base_lemma_masks",
    "load_deriv_meta",
    "load_identity_meta",
    "merge_word_streams",
    "read_split_map",
    "stream_word_morphs",
    "upstream_digests",
]
