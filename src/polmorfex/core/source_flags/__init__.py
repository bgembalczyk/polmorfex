"""Which sources an item came from, as a bit mask."""

from polmorfex.core.source_flags.capability import Capability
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
    SOURCES,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.functions import (
    data_kinds,
    flag_columns,
    format_flags,
    format_short_sources,
    format_sources,
    load_public_manifest,
    mask_from_csv,
    mask_from_flags,
    public_source_ids,
    public_source_mask,
    require_supported,
    select_sources,
    source_names,
    sources_with,
    spec_of,
)
from polmorfex.core.source_flags.source_flag import (
    SourceFlag,
)
from polmorfex.core.source_flags.source_spec import SourceSpec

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
    "SOURCES",
    "SPECS_BY_ID",
    "Capability",
    "SourceFlag",
    "SourceSpec",
    "data_kinds",
    "flag_columns",
    "format_flags",
    "format_short_sources",
    "format_sources",
    "load_public_manifest",
    "mask_from_csv",
    "mask_from_flags",
    "public_source_ids",
    "public_source_mask",
    "require_supported",
    "select_sources",
    "source_names",
    "sources_with",
    "spec_of",
]
