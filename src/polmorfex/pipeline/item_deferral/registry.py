"""Static registry for the deferred-source-rows package."""

from typing import TYPE_CHECKING

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from polmorfex.pipeline.item_deferral.dataclasses import (
        ItemDeferralSpec,
    )

ITEM_DEFERRAL_SPECS: SourceRegistry[ItemDeferralSpec] = SourceRegistry(
    "ITEM_DEFERRAL_SPECS",
    {},
)

__all__ = ["ITEM_DEFERRAL_SPECS"]
