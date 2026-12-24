"""Which sources an item came from, as a bit mask."""

from polmorfex.core.source_flags.constants import (
    ALL_SOURCES,
    DISABLED_BY_DEFAULT,
    INFLECTION_SOURCES,
    LEMMA_SOURCES,
    PUBLIC_LICENSES,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.enums import Capability, SourceFlag
from polmorfex.core.source_flags.functions import (
    load_public_manifest,
    public_source_ids,
    require_supported,
    select_sources,
)
from polmorfex.core.source_flags.source_spec import SourceSpec

__all__ = [
    "ALL_SOURCES",
    "DISABLED_BY_DEFAULT",
    "INFLECTION_SOURCES",
    "LEMMA_SOURCES",
    "PUBLIC_LICENSES",
    "SPECS_BY_ID",
    "Capability",
    "SourceFlag",
    "SourceSpec",
    "load_public_manifest",
    "public_source_ids",
    "require_supported",
    "select_sources",
]
