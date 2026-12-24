"""Which sources an item came from, as a bit mask."""

from polmorfex.core.source_flags.constants import (
    ALL_SOURCES,
    DISABLED_BY_DEFAULT,
    FULL_NAMES,
    INFLECTION_SOURCES,
    LEMMA_SOURCES,
    MASK_BY_NAME,
    MASKS,
    PUBLIC_LICENSES,
    SOURCES,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.enums import Capability, SourceFlag
from polmorfex.core.source_flags.functions import (
    flag_columns,
    format_flags,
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
)
from polmorfex.core.source_flags.source_spec import SourceSpec

__all__ = [
    "ALL_SOURCES",
    "DISABLED_BY_DEFAULT",
    "FULL_NAMES",
    "INFLECTION_SOURCES",
    "LEMMA_SOURCES",
    "MASKS",
    "MASK_BY_NAME",
    "PUBLIC_LICENSES",
    "SOURCES",
    "SPECS_BY_ID",
    "Capability",
    "SourceFlag",
    "SourceSpec",
    "flag_columns",
    "format_flags",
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
]
