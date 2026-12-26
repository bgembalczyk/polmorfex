"""The source registry: what the pipeline knows about each source."""

from polmorfex.core.source_flags.constants import (
    DISABLED_BY_DEFAULT,
    PUBLIC_LICENSES,
    SPECS_BY_ID,
)
from polmorfex.core.source_flags.functions import (
    public_licenses,
    public_source_ids,
    require_supported,
    select_sources,
)
from polmorfex.core.source_flags.source_spec import SourceSpec

__all__ = [
    "DISABLED_BY_DEFAULT",
    "PUBLIC_LICENSES",
    "SPECS_BY_ID",
    "SourceSpec",
    "public_licenses",
    "public_source_ids",
    "require_supported",
    "select_sources",
]
