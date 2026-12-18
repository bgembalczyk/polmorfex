"""Unified word-to-morph decompositions and morph inventories."""

from polmorfex.pipeline.morph_inventory.constants import (
    DEFAULT_STEM_SAMPLE_MODULUS,
    DEFAULT_WORD_SAMPLE_MODULUS,
    EMPTY_ID,
    EMPTY_INFL,
    WORD_MORPHS_COLUMNS,
)
from polmorfex.pipeline.morph_inventory.functions import (
    build_morph_inventory,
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

__all__ = [
    "DEFAULT_STEM_SAMPLE_MODULUS",
    "DEFAULT_WORD_SAMPLE_MODULUS",
    "EMPTY_ID",
    "EMPTY_INFL",
    "WORD_MORPHS_COLUMNS",
    "IdentityMeta",
    "InflMeta",
    "MorphInventoryOptions",
    "MorphInventoryResult",
    "build_morph_inventory",
]
