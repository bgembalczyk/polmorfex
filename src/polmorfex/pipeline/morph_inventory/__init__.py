"""Unified word-to-morph decompositions and morph inventories."""

from polmorfex.pipeline.morph_inventory.constants import (
    DEFAULT_STEM_SAMPLE_MODULUS,
    DEFAULT_WORD_SAMPLE_MODULUS,
    EMPTY_ID,
    EMPTY_INFL,
    WORD_MORPHS_COLUMNS,
)
from polmorfex.pipeline.morph_inventory.functions import (
    assemble_inflection_pieces,
    build_morph_inventory,
    classify_propagated,
    clean_tags,
    find_seen_deriv_in_infl,
    iter_adverbs,
    iter_deriv_and_compound_only,
    iter_infl_rows,
    iter_inflection_stream,
    iter_relation_infl_meta,
    iter_uninflected,
    load_base_lemma_masks,
    load_deriv_meta,
    load_derivations_and_compounds,
    load_identity_meta,
    load_upstream_context,
    lookup_pos,
    read_split_map,
    stream_word_morphs,
    upstream_digests,
)
from polmorfex.pipeline.morph_inventory.infl_seg_row import (
    InflSegRow,
)
from polmorfex.pipeline.morph_inventory.options import (
    MorphInventoryOptions,
)
from polmorfex.pipeline.morph_inventory.result import (
    MorphInventoryResult,
)
from polmorfex.pipeline.morph_inventory.types import (
    IdentityMeta,
    InflMeta,
)
from polmorfex.pipeline.morph_inventory.upstream_context import (
    UpstreamContext,
)

__all__ = [
    "DEFAULT_STEM_SAMPLE_MODULUS",
    "DEFAULT_WORD_SAMPLE_MODULUS",
    "EMPTY_ID",
    "EMPTY_INFL",
    "WORD_MORPHS_COLUMNS",
    "IdentityMeta",
    "InflMeta",
    "InflSegRow",
    "MorphInventoryOptions",
    "MorphInventoryResult",
    "UpstreamContext",
    "assemble_inflection_pieces",
    "build_morph_inventory",
    "classify_propagated",
    "clean_tags",
    "find_seen_deriv_in_infl",
    "iter_adverbs",
    "iter_deriv_and_compound_only",
    "iter_infl_rows",
    "iter_inflection_stream",
    "iter_relation_infl_meta",
    "iter_uninflected",
    "load_base_lemma_masks",
    "load_deriv_meta",
    "load_derivations_and_compounds",
    "load_identity_meta",
    "load_upstream_context",
    "lookup_pos",
    "read_split_map",
    "stream_word_morphs",
    "upstream_digests",
]
