"""Unified word-to-morph decompositions and morph inventories."""

from polmorfex.pipeline.morph_inventory.constants import (
    DEFAULT_STEM_SAMPLE_MODULUS,
    DEFAULT_WORD_SAMPLE_MODULUS,
    EMPTY_ID,
    EMPTY_INFL,
    WORD_MORPHS_COLUMNS,
)
from polmorfex.pipeline.morph_inventory.dataclasses import (
    InflSegRow,
    MorphInventoryOptions,
    MorphInventoryResult,
    UpstreamContext,
)
from polmorfex.pipeline.morph_inventory.functions import (
    build_morph_inventory,
    clean_tags,
    find_seen_deriv_in_infl,
    iter_deriv_and_compound_only,
    iter_merged_word_records,
    iter_relation_infl_meta,
    iter_uninflected,
    load_base_lemma_masks,
    load_deriv_meta,
    load_identity_meta,
    merge_word_streams,
    read_split_map,
    stream_word_morphs,
    upstream_digests,
)

__all__ = [
    "DEFAULT_STEM_SAMPLE_MODULUS",
    "DEFAULT_WORD_SAMPLE_MODULUS",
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
    "iter_deriv_and_compound_only",
    "iter_merged_word_records",
    "iter_relation_infl_meta",
    "iter_uninflected",
    "load_base_lemma_masks",
    "load_deriv_meta",
    "load_identity_meta",
    "merge_word_streams",
    "read_split_map",
    "stream_word_morphs",
    "upstream_digests",
]
