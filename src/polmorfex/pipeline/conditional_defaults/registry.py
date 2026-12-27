"""Registry of the conditional-default rules of each source."""

from typing import TYPE_CHECKING

from polmorfex.core.source_registry import SourceRegistry

if TYPE_CHECKING:
    from polmorfex.pipeline.conditional_defaults.conditional_default import (
        ConditionalDefault,
    )

CONDITIONAL_DEFAULTS: SourceRegistry[tuple[ConditionalDefault, ...]] = (
    SourceRegistry("CONDITIONAL_DEFAULTS")
)

__all__ = ["CONDITIONAL_DEFAULTS"]
