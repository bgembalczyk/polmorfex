"""The ``_ProcessingContext`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.pipeline.inflectional_segmentation.build_counters import (
        BuildCounters,
    )
    from polmorfex.pipeline.inflectional_segmentation.options import (
        InflectionalSegmentationOptions,
    )
    from polmorfex.pipeline.inflectional_segmentation.output_tables import (
        OutputTables,
    )
    from polmorfex.pipeline.inflectional_segmentation.types import VerbBuckets


@dataclass(slots=True)
class ProcessingContext:
    """Lookup data and tables shared while processing pairs."""

    stems_by_lemma: dict[str, str]
    prefixes: tuple[str, ...]
    cond_clitics: tuple[str, ...]
    person_clitics: tuple[str, ...]
    verb_buckets: VerbBuckets
    base_cuts: dict[str, set[int]]
    tables: OutputTables
    counters: BuildCounters
    opts: InflectionalSegmentationOptions
