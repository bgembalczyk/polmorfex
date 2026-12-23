"""List derivationally segmented words and find interfix compounds.

A compound is a word of the form ``before (stem interfix)+ stem after``
whose boundaries agree with Stage 03b/02 morphology:

- ``before`` is empty or ends at a real Stage 03b/02 prefix boundary;
- ``after`` is empty or starts at a real Stage 03b/02 suffix boundary;
- no interfix starts a Stage 03b/02 suffix (e.g. ``-owiec``, ``-owaty``)
  or immediately follows a Stage 03b/02 prefix (e.g. ``nad+użyć``);
- a Stage 03b cut inside a chain stem is only accepted inside the final
  stem when that stem carries the same suffix cut on its own.

Results are written to two separate tables: ``compounds_o.tsv`` (only
the ``-o-`` interfix, including Stage 03b combining stems before ``-o``)
and ``deferred/compounds_other.tsv`` (all remaining interfixes).
"""

from polmorfex.pipeline.compound_detection.boundaries import Boundaries
from polmorfex.pipeline.compound_detection.boundary_acc import BoundaryAcc
from polmorfex.pipeline.compound_detection.chain_config import ChainConfig
from polmorfex.pipeline.compound_detection.chains import pick_longer
from polmorfex.pipeline.compound_detection.compound_detection_result import (
    CompoundDetectionResult,
)
from polmorfex.pipeline.compound_detection.compound_paths import CompoundPaths
from polmorfex.pipeline.compound_detection.compound_rows import CompoundRows
from polmorfex.pipeline.compound_detection.dataclasses import (
    CompoundDetectionOptions,
)
from polmorfex.pipeline.compound_detection.functions import (
    compound_detection_result,
    compound_summary,
    detect_compounds,
    expand_boundary_state,
    format_compound_row,
    load_relation_parents,
    o_combining_stems,
    read_prefix_suffix_splits,
    read_splits,
)
from polmorfex.pipeline.compound_detection.morphology_data import (
    MorphologyData,
)
from polmorfex.pipeline.compound_detection.word_index import WordIndex

__all__ = [
    "Boundaries",
    "BoundaryAcc",
    "ChainConfig",
    "CompoundDetectionOptions",
    "CompoundDetectionResult",
    "CompoundPaths",
    "CompoundRows",
    "MorphologyData",
    "WordIndex",
    "compound_detection_result",
    "compound_summary",
    "detect_compounds",
    "expand_boundary_state",
    "format_compound_row",
    "load_relation_parents",
    "o_combining_stems",
    "pick_longer",
    "read_prefix_suffix_splits",
    "read_splits",
]
