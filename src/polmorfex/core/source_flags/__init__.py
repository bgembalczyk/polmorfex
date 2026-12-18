"""Which sources an item came from, as a bit mask."""

from polmorfex.core.source_flags.constants import (
    ALL_SOURCES,
    FULL_NAMES,
    INFLECTION_SOURCES,
    LEMMA_SOURCES,
    MASK_BY_NAME,
    MASKS,
    NEVER_SAMPLED,
    PUBLIC_LICENSES,
    SHORT_NAMES,
)
from polmorfex.core.source_flags.functions import (
    flag_columns,
    format_flags,
    format_short_sources,
    format_sources,
    load_public_manifest,
    mask_from_csv,
    mask_from_flags,
    public_source_ids,
    public_source_mask,
    source_names,
)
from polmorfex.core.source_flags.source_flag import (
    SourceFlag,
)

__all__ = [
    "ALL_SOURCES",
    "FULL_NAMES",
    "INFLECTION_SOURCES",
    "LEMMA_SOURCES",
    "MASKS",
    "MASK_BY_NAME",
    "NEVER_SAMPLED",
    "PUBLIC_LICENSES",
    "SHORT_NAMES",
    "SourceFlag",
    "flag_columns",
    "format_flags",
    "format_short_sources",
    "format_sources",
    "load_public_manifest",
    "mask_from_csv",
    "mask_from_flags",
    "public_source_ids",
    "public_source_mask",
    "source_names",
]
