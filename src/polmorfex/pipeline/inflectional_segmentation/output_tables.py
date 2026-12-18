"""The ``_OutputTables`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.core.io import (
        SampledTsvWriter,
    )


@dataclass(slots=True)
class OutputTables:
    """The output tables the stage writes."""

    segmentations: SampledTsvWriter
    proper_segmentations: SampledTsvWriter
    propagated: SampledTsvWriter
    adverbs: SampledTsvWriter
    uninflected: SampledTsvWriter
    non_alpha: SampledTsvWriter
    alternations: SampledTsvWriter
