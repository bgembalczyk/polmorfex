"""The ``_ProcessingContext`` class."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from polmorfex.pipeline.inflectional_segmentation._build_counters import (
        _BuildCounters,
    )
    from polmorfex.pipeline.inflectional_segmentation._output_tables import (
        _OutputTables,
    )
    from polmorfex.pipeline.inflectional_segmentation.options import (
        InflectionalSegmentationOptions,
    )
    from polmorfex.pipeline.inflectional_segmentation.types import VerbBuckets


@dataclass(slots=True)
class _ProcessingContext:
    stems_by_lemma: dict[str, str]
    prefixes: tuple[str, ...]
    cond_clitics: tuple[str, ...]
    person_clitics: tuple[str, ...]
    verb_buckets: VerbBuckets
    base_cuts: dict[str, set[int]]
    tables: _OutputTables
    counters: _BuildCounters
    opts: InflectionalSegmentationOptions
